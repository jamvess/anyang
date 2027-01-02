"""The room state of a session on the database (specs/features/tutor/room-answers-db.md §2.2).

The check flows of the local demo (photo_check.py, room_chat.py) talk to the room only through
`RoomState`; this one reads and writes the session's rows with the user's JWT, so the room with
a token uses the same flows: the pending problem from `problems`, the hint ladder from
`attempts` and `problems.working_steps`, the next problem from the generator of #131, and the
conversation in `messages`. One instance per request, bound to one session; the store calls run
in the thread pool because the Supabase client blocks.

A failure to read or write inside the stream is logged and the stream goes on: what the student
sees is already on screen (§2.2 item 6, §2.3 item 4).
"""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import cast
from uuid import UUID

from starlette.concurrency import run_in_threadpool

from app.ai.call_context import AICallContext
from app.ai.gateway import Gateway
from app.auth import AuthContext
from app.db.buddy import BuddyRepository
from app.db.errors import DbUnavailableError
from app.db.planner import PlannerRepository
from app.db.room import RoomRepository, SessionRecord
from app.db.room_problems import (
    ProblemRecord,
    ProblemRepository,
    ProgressChangedError,
    ProgressFacts,
)
from app.domain.bkt import Level, Mode, record_attempt
from app.domain.checker import CheckResult, ErrorType
from app.domain.exam_prep import bangkok_today, days_left
from app.domain.intent import Scope
from app.domain.room import TopicFacts, text_latex_of
from app.domain.spacing import (
    NO_ROUND,
    ReviewSchedule,
    after_attempt,
    failed_review,
    reset_mastery,
)
from app.domain.stage_machine import Answer, covered, next_step
from app.models.room import ProblemEvent, ProgressCardEvent
from app.request_context import get_request_id
from app.services import (
    room_db,
    room_end_offer,
    room_intent,
    room_problems,
    room_sheet,
    room_stages,
)
from app.services.checker import CheckProblem
from app.services.room_buddy import Answered, BuddyRoom
from app.services.room_state import (
    STUDENT,
    STUDENT_NOTES,
    TUTOR_NOTES,
    BuddyLines,
    LadderProgress,
    PendingPreview,
    PendingProblem,
    _memory_state,
    saved_conversation,
)
from app.settings import get_settings

log = logging.getLogger(__name__)


def _pending_of(record: ProblemRecord, text_latex: str | None = None) -> PendingProblem:
    return PendingProblem(
        problem_id=str(record.id),
        problem=CheckProblem(
            text=record.text,
            reference_answer=record.reference_answer,
            answer_format=record.answer_format,  # type: ignore[arg-type]  # problems check
            solution_steps=list(record.solution_steps),
        ),
        text_latex=text_latex if text_latex is not None else text_latex_of(record.text),
        difficulty=record.difficulty,
        topic_id=str(record.topic_id),
        purpose=record.purpose,
    )


def saved_role(speaker: str, text: str) -> str:
    """`messages.role` of a line the server remembers (§2.2 item 6): its notes are `system`,
    what is said is `user` or `tutor`. A note of the student's side is never the tutor's."""
    if speaker == STUDENT:
        return "system" if text.startswith(STUDENT_NOTES) else "user"
    return "system" if text.startswith(TUTOR_NOTES) else "tutor"


class DbRoomState:
    def __init__(
        self,
        gateway: Gateway,
        repo: RoomRepository,
        problems: ProblemRepository,
        auth: AuthContext,
        session: SessionRecord,
        *,
        local: bool,
        open_problem: ProblemRecord | None = None,
        student_text: str | None = None,
        now: datetime | None = None,
        planner: PlannerRepository | None = None,
        buddy: BuddyRepository | None = None,
    ) -> None:
        """``student_text`` is the message the student typed in this request: saved as `user`
        whatever it starts with, so typing `(ยืนยันคำตอบ)` does not hide it (self-review).
        ``now`` is the request's clock (`get_now`): review rounds count days from its date in
        Bangkok (spaced-review.md §2.2). ``planner`` gives the session's mode and records the
        choice of the next problem (planner-room.md §2.3, §2.5). ``buddy`` gives the buddy its
        rows; without it the buddy stays quiet (buddy-room.md AC-16)."""
        self._gateway = gateway
        self._repo = repo
        self._problems = problems
        self._auth = auth
        self._session = session
        self._local = local
        self._student_text = student_text
        self._now = now
        self._planner = planner
        self._buddy = buddy
        # The pending problem once read; the router may already have it.
        self._pending: PendingProblem | None = None
        self._loaded = False
        self._records: dict[str, ProblemRecord] = {}
        self._ended: set[str] = set()  # problems this request has ended
        # What the stage machine needs of each problem this request counted (stage-room.md
        # §2.4): the check, the error type, and the topic's level after the BKT step.
        self._checks: dict[str, tuple[bool, bool]] = {}  # (correct, independent)
        self._levels: dict[str, tuple[TopicFacts, Level, Mode]] = {}
        self._steps: dict[str, room_stages.Answered | None] = {}
        self._errors: dict[str, ErrorType | None] = {}  # the buddy's last error (buddy-room §2.2)
        self._passed_now: set[str] = set()  # the answer passed the topic (session-end-offer §2.2)
        if open_problem is not None:
            self._set_pending(open_problem)

    @property
    def call_context(self) -> AICallContext:
        return AICallContext(self._auth.tenant_id, self._auth.user_id, self._session.id)

    def _set_pending(self, record: ProblemRecord | None, text_latex: str | None = None) -> None:
        self._loaded = True
        if record is None:
            self._pending = None
            return
        self._records[str(record.id)] = record
        self._pending = _pending_of(record, text_latex)

    async def _db[T](self, what: str, call: Callable[[], T], default: T) -> T:
        try:
            return await run_in_threadpool(call)
        except DbUnavailableError:
            log.warning(
                "room state: %s failed (request_id=%s, session_id=%s)",
                what,
                get_request_id(),
                self._session.id,
            )
            return default

    async def _is_pending(self, key: str, problem: PendingProblem) -> bool:
        """A confirm checks the problem of its photo, which may have ended since (a stale
        preview): it is explained, but moves nothing (like the demo · demo-room.md §2 K 9)."""
        current = await self.pending_problem(key)
        return current is not None and current.problem_id == problem.problem_id

    async def _end(self, problem: PendingProblem) -> bool:
        if problem.problem_id not in self._ended:
            problem_id = UUID(problem.problem_id)

            def end() -> bool:
                # False: another request ended it first and counts it (self-review PR #135).
                return self._problems.end_problem(problem_id) is not False

            if await self._db("end problem", end, False):
                self._ended.add(problem.problem_id)
        return problem.problem_id in self._ended

    async def load_pending(self) -> None:
        """Read the open problem now, strictly: a DB failure raises `DbUnavailableError`, so the
        photo and confirm paths answer 503 before the stream instead of "no problem to answer"
        (storage-image-store.md §2.4 item 4 · self-review #198)."""
        if not self._loaded:
            record = await run_in_threadpool(self._problems.session_problem, self._session.id)
            self._set_pending(record)

    async def pending_problem(self, key: str) -> PendingProblem | None:
        """The open problem, read leniently if not loaded yet: a DB failure logs and gives None.
        Each token path loads it strictly first, so this read does not run there: typed messages
        pass `open_problem` from the router (room-answers-db.md §2.1 item 1 · AC-15), photos and
        confirm call `load_pending()` (storage-image-store.md §2.4 item 4 · AC-16)."""
        if not self._loaded:
            record = await self._db(
                "pending problem", lambda: self._problems.session_problem(self._session.id), None
            )
            self._set_pending(record)
        return self._pending

    # The preview waits a few seconds for its confirm: in the memory of the process, in the
    # store of the default state (§2.2 item 8 · one instance is enough for the demo).

    async def set_preview(self, key: str, preview: PendingPreview) -> None:
        await _memory_state().set_preview(key, preview)

    async def take_preview(self, key: str) -> PendingPreview | None:
        return await _memory_state().take_preview(key)

    async def restore_preview(self, key: str, preview: PendingPreview) -> None:
        await _memory_state().restore_preview(key, preview)

    async def start_session(self, key: str) -> None:
        return None

    async def record_check(
        self,
        key: str,
        pending: PendingProblem,
        is_correct: bool,
        independent: bool = True,
        error_type: ErrorType | None = None,
    ) -> None:
        """Called when code decides the problem is over (right, solution, give up): it ends
        now, before the explanation, so a tutor that fails or a client that leaves cannot leave
        it open with its attempt saved (§2.2 items 4-5 · self-review). Then the topic's mastery
        takes its one BKT step (topic-progress-db.md §2), only for a problem this request
        ended: one that stays open could be answered again and counted twice."""
        if await self._is_pending(key, pending) and await self._end(pending):
            self._checks[pending.problem_id] = (is_correct, independent)
            self._errors[pending.problem_id] = error_type
            await self._record_progress(pending, is_correct, independent)
            # The stage moves now too, before the tutor speaks: an explanation that fails or a
            # client that leaves cannot skip it (stage-room.md §2.4 item 1 · self-review).
            now = self._now or datetime.now(UTC)
            self._steps[pending.problem_id] = await self._answered(pending, now, error_type)

    async def _record_progress(
        self, pending: PendingProblem, is_correct: bool, independent: bool
    ) -> None:
        """One BKT step from the row as read. A rating saved after the read makes the write fail
        (0015 · self-rating-stars.md §2.2): read again and take the step from the new rating,
        once; a second change gives up, like any other failed write (logged)."""
        for _ in range(2):
            try:
                await self._progress_step(pending, is_correct, independent)
                return
            except ProgressChangedError:
                continue
        log.warning(
            "room state: topic progress changed twice during a write (request_id=%s, "
            "session_id=%s)",
            get_request_id(),
            self._session.id,
        )

    async def _progress_step(
        self, pending: PendingProblem, is_correct: bool, independent: bool
    ) -> None:
        cfg = get_settings().learning
        topic_id = UUID(str(pending.topic_id))
        prep_id = self._session.exam_prep_id
        failed = object()  # a read that failed: no write from a wrong start (§2.3 item 2)
        # Reads at once: they run before the tutor speaks (self-review PR #135). The prep is for
        # its exam date (spaced-review.md §2.2): without it the rounds stay as they are (§2.3 3).
        # The level is in the session's mode (planner-room.md §2.5).
        # The skills give the coverage the level needs (stage-room.md §2.2 item 2): unread, no
        # write, so a database error never passes a topic (self-review).
        row, topics, prep, mode, skills = await asyncio.gather(
            self._db("topic progress", lambda: self._problems.get_topic_progress(topic_id), failed),
            self._db("topics", lambda: self._problems.list_topics(prep_id), None),
            self._db("prep", lambda: self._repo.get_prep(prep_id), None),
            room_problems.session_mode(self._planner, prep_id, self._session.id),
            self._db("skills", lambda: self._problems.list_skills(topic_id), None),
        )
        if row is failed or topics is None or skills is None:  # skills: stage-room.md §2.2 item 2
            return
        facts = row if isinstance(row, ProgressFacts) else None
        before = room_problems.progress_state(facts, cfg)
        after = record_attempt(before, is_correct, pending.difficulty, independent, cfg)
        if after is before:  # not independent: does not count (bkt.count_only_independent)
            return
        topic = next((t for t in topics if t.id == topic_id), None)
        stars = (topic.importance or 0) if topic else 0
        correct_n = facts.correct_n if facts else 0
        was = facts.level if facts else "not_started"
        review = pending.purpose == "review"
        if failed_review(was=was, review=review, is_correct=is_correct, cfg=cfg.spacing):
            after = replace(after, mastery=reset_mastery(after.mastery, cfg))
        # stage-room.md §2.2 item 1: an independent right answer covers the problem's skill once
        coverage = dict(facts.skill_coverage) if facts else {}
        record = self._records.get(pending.problem_id)
        skill_id = record.skill_id if record else None
        counts_skill = is_correct and independent and skill_id is not None
        if counts_skill:
            coverage[skill_id] = coverage.get(skill_id, 0) + 1  # type: ignore[index]
        skills_covered = covered(room_stages.skill_states(skills, coverage), cfg)
        level = room_problems.topic_level(after, stars, cfg, mode, skills_covered)
        current = ReviewSchedule(facts.review_step, facts.next_review_at) if facts else NO_ROUND
        rounds = after_attempt(  # spaced-review.md §2.2 · no exam date: no new round (§2.3 3)
            was=was,
            now=level,
            review=review,
            is_correct=is_correct,
            current=current,
            today=bangkok_today(self._now or datetime.now(UTC)),
            exam_date=prep.exam_date if prep else None,
            cfg=cfg.spacing,
        )
        fields = {
            "tenant_id": self._auth.tenant_id,
            "user_id": self._auth.user_id,
            "exam_prep_id": prep_id,
            "topic_id": topic_id,
            "mastery": after.mastery,
            "level": level,
            "attempts_n": after.attempts,
            "correct_n": correct_n + is_correct,
            "d_max": after.d_max,
            "review_step": rounds.step,  # spaced-review.md §2.3 item 1
            "next_review_at": rounds.next_review_at,
            # the database sets it to its own now() (0015); sent for the fakes of the tests
            "last_seen_at": datetime.now(UTC),
            # what this step was computed from: a newer rating refuses the write (0015). The
            # rating goes with its time: an upsert checks the row it would insert (0012's
            # "rating and time together") before it finds the conflict.
            "self_rating": facts.self_rating if facts else None,
            "self_rated_at": facts.self_rated_at if facts else None,
        }
        if counts_skill:  # only when it changes: an upsert keeps the column otherwise
            fields["skill_coverage"] = coverage

        def save() -> bool:
            self._problems.save_topic_progress(**fields)
            return True

        saved = await self._db("save topic progress", save, False)
        if topic is not None:
            self._levels[pending.problem_id] = (topic, cast(Level, level), mode)
        # Said to the student (session-end-offer.md §2.2): only a right answer that was saved. A
        # new mode lowers the target, so even a wrong answer can turn the level to passed.
        if saved and is_correct and level == "passed" and was != "passed":
            self._passed_now.add(pending.problem_id)

    async def record_answer(
        self,
        key: str,
        pending: PendingProblem,
        lines: list[str],
        result: CheckResult,
        independent: bool,
    ) -> None:
        """One `attempts` row (§2.3 item 1)."""
        if pending.problem_id not in self._records:
            await self.pending_problem(key)  # the row of the problem, for its skill
        record = self._records.get(pending.problem_id)
        fields = {
            "tenant_id": self._auth.tenant_id,
            "user_id": self._auth.user_id,
            "problem_id": UUID(pending.problem_id),
            "topic_id": record.topic_id if record else UUID(str(pending.topic_id)),
            "skill_id": record.skill_id if record else None,  # a stale preview's problem
            "answer_text": "\n".join(lines),
            "verdict": result.verdict,
            "is_correct": result.is_correct,
            "final_answer_correct": result.final_answer_correct,
            "error_type": result.error_type,
            "first_wrong_line": result.first_wrong_line,
            "evidence": result.evidence,
            "method": result.method,
            "decided_by": result.decided_by,
            "confidence": result.confidence,
            "independent": independent,
        }
        await self._db("insert attempt", lambda: self._problems.add_attempt(**fields), None)

    async def ladder(self, key: str, pending: PendingProblem) -> LadderProgress | None:
        # AM-07 as it is outside the local demo (§2.2 item 2); a stale preview gets no hint.
        if not self._local or not await self._is_pending(key, pending):
            return None
        problem_id = UUID(pending.problem_id)
        wrong = await self._db(
            "wrong attempts", lambda: self._problems.count_wrong_attempts(problem_id), 0
        )
        return LadderProgress(wrong_before=wrong, steps_before=await self._saved_steps(problem_id))

    async def steps_before(self, key: str, pending: PendingProblem) -> int | None:
        if not await self._is_pending(key, pending):
            return None
        return await self._saved_steps(UUID(pending.problem_id))

    async def _saved_steps(self, problem_id: UUID) -> int:
        return await self._db("working steps", lambda: self._problems.working_steps(problem_id), 0)

    async def note_try(
        self, key: str, pending: PendingProblem, *, wrong: bool = False, steps: int = 0
    ) -> None:
        # A wrong answer is counted by its attempts row (§2.2 item 3).
        if steps and await self._is_pending(key, pending):
            problem_id = UUID(pending.problem_id)
            await self._db(
                "add working steps",
                lambda: self._problems.add_working_steps(problem_id, steps),
                None,
            )

    async def progress_card(self, key: str) -> ProgressCardEvent | None:
        return None  # the card comes when the room opens (#131)

    async def next_problem(self, key: str, answered: PendingProblem) -> PendingProblem | None:
        """§2.2 item 5: a new problem in this session once the answered one has ended. An
        answer to a problem that is no longer pending (a stale preview) moves nothing; a
        problem that could not be ended gets no next one, or the generator would give it
        again as the open problem of its topic (self-review)."""
        if not await self._is_pending(key, answered) or not await self._end(answered):
            return None
        prep_id = self._session.exam_prep_id
        prep = await self._db("prep", lambda: self._repo.get_prep(prep_id), None)
        if prep is None:  # no exam date for the planner (planner-room.md §2.6 item 4)
            self._set_pending(None)
            return None
        now = self._now or datetime.now(UTC)
        today = bangkok_today(now)
        found = await room_problems.next_problem(
            self._gateway,
            self._problems,
            self._planner,
            self._auth,
            prep,
            self._session,
            days_left(prep.exam_date, today=today),
            self.call_context,
            today,
            now,
            # The step record_check took; none taken: the old rule (stage-room.md §2.4 item 5).
            self._steps.get(
                answered.problem_id, room_stages.Answered(UUID(str(answered.topic_id)), None)
            ),
        )
        if found is None:
            self._set_pending(None)
            return None
        record, text_latex = found
        self._set_pending(record, text_latex)
        return self._pending

    async def _answered(
        self, answered: PendingProblem, now: datetime, error_type: ErrorType | None
    ) -> room_stages.Answered | None:
        """The stage machine's step after the answer (stage-room.md §2.4 items 1-2), saved; its
        step is None when the BKT step was not taken or the input cannot be read (§2.4 item 5).
        A give-up comes with `no_answer` (§10 item 6)."""
        if self._planner is None:
            return None
        topic_id = UUID(str(answered.topic_id))
        check = self._checks.get(answered.problem_id)
        after = self._levels.get(answered.problem_id)
        if check is None or after is None:
            return room_stages.Answered(topic_id, None)
        topic, level, mode = after
        correct, independent = check
        record = self._records.get(answered.problem_id)
        last = (record.skill_id if record else None, answered.difficulty)
        prep_id = self._session.exam_prep_id
        state = await room_stages.topic_state(
            self._problems, self._planner, prep_id, topic, level, now, last
        )
        if state is None:
            return room_stages.Answered(topic_id, None)
        error = None if correct else error_type
        step = next_step(state, Answer(correct, error, independent), mode, get_settings().learning)
        await room_stages.save_step(self._planner, prep_id, self._session.id, topic_id, step, mode)
        return room_stages.Answered(topic_id, step)

    async def tutor_voice(self, key: str) -> dict[str, str]:
        return await room_db.read_voice(self._repo, self._session.id)

    async def scope(self, key: str) -> Scope:
        return await room_intent.read_scope(self._problems, self._session)

    async def sheet(
        self, key: str, topic_id: str | None, scope: Scope | None = None
    ) -> dict[str, str]:
        if topic_id is None:
            return {}
        topics = (scope or await self.scope(key)).facts
        return await room_sheet.read_sheet(self._problems, topics, UUID(topic_id))

    async def buddy_scene(
        self, key: str, answered: PendingProblem, explanation: str
    ) -> BuddyLines | None:
        """buddy-room.md §2: only for a problem this request ended (§2.1 item 1); a stale
        preview's problem, or a room without the buddy's rows, gets none."""
        check = self._checks.get(answered.problem_id)
        if self._buddy is None or check is None:
            return None
        record = self._records.get(answered.problem_id)
        step = self._steps.get(answered.problem_id)
        room = BuddyRoom(
            self._gateway,
            self._buddy,
            self._repo,
            self._problems,
            self._planner,
            self._auth,
            self._session,
            self.call_context,
        )
        return await room.scene(
            Answered(
                problem=answered.problem,
                topic_id=UUID(str(answered.topic_id)),
                skill_id=record.skill_id if record else None,
                is_correct=check[0],
                error_type=self._errors.get(answered.problem_id),
                step=step.step if step else None,
            ),
            explanation,
        )

    async def end_offer(self, key: str, answered: PendingProblem) -> str | None:
        """session-end-offer.md §2.1: only for a problem this request ended, so never while one
        is open nor for a stale preview's problem."""
        if answered.problem_id not in self._ended:
            return None
        return await room_end_offer.offer_to_end(
            self._repo,
            self._problems,
            self._planner,
            self._session,
            self._now or datetime.now(UTC),
            topic_passed_now=answered.problem_id in self._passed_now,
        )

    async def remember(
        self, key: str, role: str, text: str, intent: str | None = None
    ) -> UUID | None:
        own_words = role == STUDENT and text == self._student_text
        saved = "user" if own_words else saved_role(role, text)
        # Only a message with an intent passes one (the repository's default is null).
        tagged = {"intent": intent} if intent is not None and saved == "user" else {}
        record = await self._db(
            "save message",
            lambda: self._repo.add_message(
                tenant_id=self._auth.tenant_id,
                session_id=self._session.id,
                role=saved,
                content=text,
                input_mode="text" if saved == "user" else None,
                **tagged,
            ),
            None,
        )
        return record.id if record is not None else None

    async def set_intent(self, key: str, message_id: UUID | None, intent: str) -> None:
        """A failure is logged and the room goes on: the reply matters more than the tag."""
        if message_id is None:  # the message itself was not saved (logged by `remember`)
            return
        await self._db("set intent", lambda: self._repo.set_intent(message_id, intent), None)

    async def remember_card(self, key: str, card: ProblemEvent) -> None:
        """Only the session's open problem: a stale preview's ended problem sent again is not
        kept, or the last card after a reload would not be the one answers are checked
        against (problem-card-history.md §6 item 6 · self-review)."""
        current = await self.pending_problem(key)
        if current is None or current.problem_id != card.problem_id:
            return
        await room_db.save_problem_card(self._repo, self._auth, self._session.id, card)

    async def conversation(self, key: str) -> list[tuple[str, str]]:
        messages = await self._db(
            "conversation", lambda: self._repo.list_messages(self._session.id), []
        )
        turns = get_settings().learning.session.context_recent_turns
        return saved_conversation(((m.role, m.content) for m in messages), turns)
