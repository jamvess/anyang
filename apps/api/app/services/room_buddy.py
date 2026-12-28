"""The buddy's scene in the room on the database (specs/features/tutor/buddy-room.md · TM-05).

After the tutor's explanation of an answer that ended the problem, code builds `BuddyState` from
the database (§2.2), `buddy_decide` picks the role and the seed (app/domain/buddy.py), and only
then `buddy_scene` writes the words (§2.4 · CLAUDE.md rule 1). The scene is saved as messages and
one `buddy_events` row (§2.5). Anything that fails leaves the room as it was: no scene, a log
line, and the room goes on to the next problem (§2.4 item 4, §2.6).
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, get_args
from uuid import UUID

import yaml
from starlette.concurrency import run_in_threadpool

from app.ai.call_context import AICallContext
from app.ai.gateway import Gateway
from app.auth import AuthContext
from app.db.buddy import BuddyEventFacts, BuddyRepository
from app.db.errors import DbUnavailableError
from app.db.planner import PlannerRepository
from app.db.room import MessageRecord, RoomRepository, SessionRecord
from app.db.room_problems import ProblemRepository, SkillFacts
from app.domain.buddy import BuddyScene, BuddyState, Frequency, buddy_decide
from app.domain.checker import ErrorType
from app.domain.profile import prompt_persona_text
from app.domain.stage_machine import Step
from app.models.room import TokenEvent
from app.models.tutor_ai import BuddySceneResult
from app.request_context import get_request_id
from app.services import room_problems
from app.services.checker import CheckProblem, solution_steps_text
from app.services.room_db import names_of, preset_tutor_name
from app.services.room_state import STUDENT, BuddyLines, speaker_of
from app.services.tutor_turn import call_scope
from app.settings import get_settings

log = logging.getLogger(__name__)

NONE = "none"
# §2.4 item 2: the tutor answers in the same scene (ai-orchestration §2.1.4).
NEEDS_TUTOR = frozenset({"ask_trap", "wrong_demo", "off_topic"})
# §2.4 item 1 · spec §10 item 6: the buddy that encourages never sees the answer, so the blocks
# that carry it are not in its prompt at all.
_ANSWER = ("reference_answer", "solution_steps")
_WITHHELD = ("answer_withheld", "steps_withheld")


@dataclass(frozen=True)
class Answered:
    """The answer that just ended the problem, as the room state knows it."""

    problem: CheckProblem
    topic_id: UUID
    skill_id: UUID | None
    is_correct: bool
    error_type: ErrorType | None
    step: Step | None


class _Unread(Exception):
    """A read the buddy cannot go without (§2.6: fail closed)."""


@lru_cache
def role_rules(version: str) -> Mapping[str, str]:
    """The rules of each role, kept with the prompt (prompts/buddy_scene/<version>.rules.yaml)."""
    path = get_settings().env.prompts_dir / "buddy_scene" / f"{version}.rules.yaml"
    rules = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {str(role): str(text) for role, text in rules.items()}


def _rules(role: str) -> str:
    version = get_settings().ai.purposes["buddy_scene"].prompt
    return role_rules(version)[role]


def turns_since_buddy(messages: Sequence[MessageRecord]) -> int | None:
    """§2.2: the student's lines after the buddy's latest one, the photo and confirm notes
    (`system` rows of the student's side) included; None if the buddy never spoke."""
    last = max((i for i, m in enumerate(messages) if m.role == "buddy"), default=None)
    if last is None:
        return None
    return sum(
        1
        for m in messages[last + 1 :]
        if m.content is not None and speaker_of(m.role, m.content) == STUDENT
    )


def hardest_skill(skills: Sequence[SkillFacts], wrong: Mapping[UUID, int]) -> str | None:
    """§2.3: the skill the user got wrong most; a tie goes to the larger exam_freq, then to the
    order of `topic_skills`."""
    if not skills:
        return None
    ranked = sorted(
        enumerate(skills), key=lambda item: (-wrong.get(item[1].id, 0), -item[1].exam_freq, item[0])
    )
    return ranked[0][1].name


def _frequency(params: Mapping[str, Any] | None) -> Frequency | None:
    value = params.get("frequency") if params else None
    return value if value in get_args(Frequency) else None  # type: ignore[return-value]


def _text(params: Mapping[str, Any], key: str) -> str:
    return prompt_persona_text(params.get(key)) or NONE


def scene_input(
    scene: BuddyScene,
    problem: CheckProblem,
    explanation: str,
    params: Mapping[str, Any],
    tutor_name: str,
) -> dict[str, str]:
    """§2.4 item 1: the input of `buddy_scene` (the room and evals/run_buddy_scene.py)."""
    withheld = scene.role == "encourage"
    answer_name, steps_name = _WITHHELD if withheld else _ANSWER
    return {
        "role": scene.role,
        "seed": scene.seed or NONE,
        "rules": _rules(scene.role),
        "problem": problem.text,
        "answer_name": answer_name,
        "answer": NONE if withheld else problem.reference_answer,
        "steps_name": steps_name,
        "steps": NONE if withheld else solution_steps_text(problem),
        "explanation": explanation,
        "buddy_name": _text(params, "name"),
        "buddy_pronoun": _text(params, "self_pronoun"),
        "call_user": _text(params, "call_user"),
        "personality": _text(params, "personality"),
        "tutor_name": tutor_name,
    }


def usable(scene: BuddyScene, result: BuddySceneResult) -> bool:
    """§2.4 item 2: a role whose tutor answers in the same scene needs that answer."""
    return result.tutor is not None or scene.role not in NEEDS_TUTOR


class BuddyRoom:
    """One request's buddy: the repositories of the room, bound to its session."""

    def __init__(
        self,
        gateway: Gateway,
        buddy: BuddyRepository,
        repo: RoomRepository,
        problems: ProblemRepository,
        planner: PlannerRepository | None,
        auth: AuthContext,
        session: SessionRecord,
        call_context: AICallContext,
    ) -> None:
        self._gateway = gateway
        self._buddy = buddy
        self._repo = repo
        self._problems = problems
        self._planner = planner
        self._auth = auth
        self._session = session
        self._call_context = call_context

    def _log(self, what: str) -> None:
        log.warning(
            "buddy: %s (request_id=%s, session_id=%s)", what, get_request_id(), self._session.id
        )

    async def _must[T](self, what: str, call: Callable[[], T]) -> T:
        try:
            return await run_in_threadpool(call)
        except DbUnavailableError as error:
            self._log(f"{what} not read, no buddy")
            raise _Unread(what) from error

    async def _may[T](self, what: str, call: Callable[[], T], default: T) -> T:
        try:
            return await run_in_threadpool(call)
        except DbUnavailableError:
            self._log(f"{what} not read, left empty")
            return default

    async def scene(self, answered: Answered, explanation: str) -> BuddyLines | None:
        try:
            found = await self._decide(answered)
        except _Unread:
            return None
        if found is None:
            return None
        scene, params, tutor_name = found
        result = await self._write(scene, answered, explanation, params, tutor_name)
        if result is None:
            return None
        return await self._save(scene, answered, result)

    async def _decide(self, answered: Answered) -> tuple[BuddyScene, Mapping[str, Any], str] | None:
        """§2.2: the state from the database, then the rules. A disabled or muted buddy reads
        nothing more."""
        profile = await self._must("profile", self._repo.profile_facts)
        buddy = profile.buddy
        frequency = _frequency(buddy.params if buddy else None)
        if buddy is None or not buddy.enabled or buddy.params is None or frequency is None:
            return None
        session_id = self._session.id
        if await self._must("buddy_muted", lambda: self._buddy.buddy_muted(session_id)):
            return None
        events = await self._must("buddy_events", lambda: self._buddy.session_events(session_id))
        used = await self._must("used seeds", self._buddy.used_seeds)
        messages = await self._must("messages", lambda: self._repo.list_messages(session_id))
        # SA-09: after a distress message the buddy stays quiet for the rest of the session
        # (intent-router.md §2.3 item 6 · no joke right after someone said they are not ok).
        if any(m.intent == "distress" for m in messages):
            return None
        mode = await room_problems.session_mode(
            self._planner, self._session.exam_prep_id, session_id
        )
        step = answered.step
        done = step is not None and step.stage == "done"
        state = BuddyState(
            enabled=True,
            frequency=frequency,
            muted=False,
            mode=mode,
            problem_pending=False,  # §2.1 item 2: only answers that ended the problem get here
            count_in_topic=sum(1 for e in events if e.topic_id == answered.topic_id),
            turns_since_buddy=turns_since_buddy(messages),
            intent=None,  # §2.1 item 5
            fail_streak=step.fail_streak if step else 0,
            last_error_type=answered.error_type,
            topic_just_done=done,
            teach_back_asked=_asked_teach_back(events, answered.topic_id),
            hardest_skill=await self._hardest(answered.topic_id) if done else None,
            teach_just_ended=step is not None and step.teach is not None,
            traps=tuple(await self._skill_list("traps", self._buddy.traps, answered.skill_id)),
            practice_right=step is not None and step.stage == "practice" and answered.is_correct,
            mistakes=tuple(
                await self._skill_list("mistakes", self._buddy.mistakes, answered.skill_id)
            ),
            user_error_types=await self._error_types(answered),
            used_seeds=used,
        )
        scene = buddy_decide(state, get_settings().learning)
        if scene is None:
            return None
        tutor_name = prompt_persona_text(names_of(profile).tutor_name) or preset_tutor_name()
        return scene, buddy.params, tutor_name

    async def _skill_list[T](
        self, what: str, read: Callable[[UUID], list[T]], skill_id: UUID | None
    ) -> list[T]:
        if skill_id is None:  # §2.2: a problem with no skill has no traps or mistakes
            return []
        return await self._may(what, lambda: read(skill_id), [])

    async def _error_types(self, answered: Answered) -> frozenset[ErrorType]:
        """§2.2: this answer's error counts too (a give-up has no attempts row)."""
        found: frozenset[str] = frozenset()
        if answered.skill_id is not None:
            skill_id = answered.skill_id
            found = await self._may(
                "attempts", lambda: self._buddy.user_error_types(skill_id), frozenset()
            )
        if answered.error_type is not None:
            found = found | {answered.error_type}
        return found  # type: ignore[return-value]  # attempts.error_type check

    async def _hardest(self, topic_id: UUID) -> str | None:
        skills = await self._may("skills", lambda: self._problems.list_skills(topic_id), [])
        wrong = await self._may("wrong attempts", lambda: self._buddy.wrong_counts(topic_id), {})
        return hardest_skill(skills, wrong)

    async def _write(
        self,
        scene: BuddyScene,
        answered: Answered,
        explanation: str,
        params: Mapping[str, Any],
        tutor_name: str,
    ) -> BuddySceneResult | None:
        """§2.4: the words, from the prompt. A failure or a scene without the tutor's answer
        where the role needs one is no scene."""
        values = scene_input(scene, answered.problem, explanation, params, tutor_name)
        try:
            with call_scope(self._call_context):
                result = await self._gateway.call("buddy_scene", values, BuddySceneResult)
        except Exception:  # the model, the schema after retries, anything: the room goes on
            log.warning("buddy_scene failed (session_id=%s)", self._session.id, exc_info=True)
            return None
        if not usable(scene, result):
            self._log(f"buddy_scene {scene.role} came without the tutor's answer, not shown")
            return None
        return result

    async def _save(
        self, scene: BuddyScene, answered: Answered, result: BuddySceneResult
    ) -> BuddyLines:
        """§2.5: the messages (buddy, then tutor), then one `buddy_events` row. A failed write
        is logged; what was said is on screen already."""
        lines = [TokenEvent(speaker="buddy", text=result.buddy)]
        # §2.4 item 2: only the roles whose tutor answers in the scene show the tutor's line;
        # a line the model wrote anyway is dropped (code decides · CLAUDE.md rule 1).
        if result.tutor is not None and scene.role in NEEDS_TUTOR:
            lines.append(TokenEvent(speaker="tutor", text=result.tutor))
        ids = [await self._save_line(line) for line in lines]
        try:
            await run_in_threadpool(
                lambda: self._buddy.add_event(
                    session_id=self._session.id,
                    topic_id=answered.topic_id,
                    role=scene.role,
                    trigger=scene.trigger,
                    seed={"text": scene.seed} if scene.seed is not None else None,
                    message_id=ids[0],
                )
            )
        except DbUnavailableError:
            self._log("buddy_events not saved")
        return BuddyLines(tuple(lines), tuple(i for i in ids if i is not None))

    async def _save_line(self, line: TokenEvent) -> UUID | None:
        try:
            record = await run_in_threadpool(
                lambda: self._repo.add_message(
                    tenant_id=self._auth.tenant_id,
                    session_id=self._session.id,
                    role=line.speaker,
                    content=line.text,
                    input_mode=None,
                )
            )
        except DbUnavailableError:
            self._log(f"{line.speaker} message not saved")
            return None
        return record.id


def _asked_teach_back(events: Sequence[BuddyEventFacts], topic_id: UUID) -> bool:
    return any(e.role == "teach_back" and e.topic_id == topic_id for e in events)
