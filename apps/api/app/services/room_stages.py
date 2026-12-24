"""The stage machine of a topic in the room on the database (specs/features/tutor/stage-room.md).

`app/domain/stage_machine.py` decides; this module reads its input with the user's JWT, writes
the stage it returns and counts the sessions since each Park (park-return.md §2.2). A read that
fails gives None (the room then follows its rule from before the stage machine · §2.4 item 5); a
write that fails is logged and the room goes on (§2.6 item 3).
"""

import asyncio
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from starlette.concurrency import run_in_threadpool

from app.db.errors import DbUnavailableError
from app.db.planner import PlannerRepository
from app.db.room_problems import ProblemRepository, ProgressFacts, SkillFacts
from app.domain.bkt import Level, Mode
from app.domain.room import TopicFacts
from app.domain.stage_machine import SkillState, Step, TopicState, covered
from app.request_context import get_request_id
from app.settings import LearningConfig

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Answered:
    """The topic of the problem that just ended, and the stage machine's step after its answer
    (None when it could not run · spec §2.4 item 5)."""

    topic_id: UUID
    step: Step | None


def skill_states(
    skills: Sequence[SkillFacts],
    coverage: Mapping[UUID, int],
    today: Mapping[UUID, int] | None = None,
) -> tuple[SkillState, ...]:
    """Spec §2.1 item 2: the skills in their order, with the independent corrects of
    `skill_coverage` and the problems of today (0 when none)."""
    counts = today or {}
    return tuple(
        SkillState(s.id, s.exam_freq, coverage.get(s.id, 0), counts.get(s.id, 0)) for s in skills
    )


async def covered_topics(
    problems: ProblemRepository, progress: Sequence[ProgressFacts], cfg: LearningConfig
) -> dict[UUID, bool]:
    """Spec §2.2 item 2: whether each topic that could pass has its skills covered. Only a row
    whose mastery reaches the threshold can pass (mastery_eff is never above it), so only those
    are read; a topic whose skills cannot be read is not covered, so a database error never
    passes it (self-review)."""
    can_pass = [p for p in progress if p.attempts_n > 0 and p.mastery >= cfg.bkt.mastery_threshold]

    async def one(row: ProgressFacts) -> tuple[UUID, bool]:
        try:
            skills = await run_in_threadpool(problems.list_skills, row.topic_id)
        except DbUnavailableError as error:
            _warn("skills", error)
            return row.topic_id, False
        return row.topic_id, covered(skill_states(skills, row.skill_coverage), cfg)

    return dict(await asyncio.gather(*(one(row) for row in can_pass)))


async def topic_state(
    problems: ProblemRepository,
    planner: PlannerRepository,
    prep_id: UUID,
    topic: TopicFacts,
    level: Level,
    now: datetime,
    last: tuple[UUID | None, int | None] | None = None,
) -> TopicState | None:
    """Spec §2.1: the topic's state for `next_step`. ``last`` is the skill and difficulty of the
    problem just answered; without it (a Start) they are the topic's latest problem's."""
    try:
        facts = await run_in_threadpool(planner.topic_stage, topic.id)
        skills = await run_in_threadpool(problems.list_skills, topic.id)
        today = await run_in_threadpool(planner.skill_counts, topic.id, now)
        if last is None:
            latest = await run_in_threadpool(problems.recent_problems, prep_id, topic.id, 1)
            last = (latest[0].skill_id, latest[0].difficulty) if latest else (None, None)
    except DbUnavailableError as error:
        _warn("stage input", error)
        return None
    coverage = facts.skill_coverage if facts else {}
    return TopicState(
        stage=facts.stage if facts else None,
        stars=topic.importance or 0,
        level=level,
        skills=skill_states(skills, coverage, today),
        current_skill_id=last[0],
        difficulty=last[1],
        fail_streak=facts.fail_streak if facts else 0,
    )


async def save_step(
    planner: PlannerRepository,
    prep_id: UUID,
    session_id: UUID,
    topic_id: UUID,
    step: Step,
    mode: Mode,
) -> None:
    """Spec §2.6: the topic's stage, fail streak and park, then the session's stage."""
    try:
        await run_in_threadpool(
            lambda: planner.save_topic_stage(
                exam_prep_id=prep_id,
                topic_id=topic_id,
                stage=step.stage,
                fail_streak=step.fail_streak,
                park_reason=step.park_reason,
            )
        )
    except DbUnavailableError as error:
        _warn("save topic stage", error)
    try:
        await run_in_threadpool(
            lambda: planner.save_session_stage(
                session_id, stage=step.stage, mode=mode, current_topic_id=topic_id
            )
        )
    except DbUnavailableError as error:
        _warn("save session stage", error)


async def parked_sessions(
    planner: PlannerRepository | None, prep_id: UUID, progress: Sequence[ProgressFacts]
) -> dict[UUID, int]:
    """park-return.md §2.2 item 2: for each topic still parked, the sessions of the prep started
    after its Park, the current one included; one read from the oldest Park. A read that fails
    counts none, so no parked topic comes back early (§2.2 item 5)."""
    parked = {p.topic_id: p.parked_at for p in progress if p.stage == "park" and p.parked_at}
    if planner is None or not parked:
        return {}
    try:
        starts = await run_in_threadpool(planner.session_starts, prep_id, min(parked.values()))
    except DbUnavailableError as error:
        _warn("session starts", error)
        return dict.fromkeys(parked, 0)
    return {topic: sum(1 for s in starts if s > at) for topic, at in parked.items()}


def _warn(what: str, error: Exception) -> None:
    log.warning("room stages: %s (request_id=%s): %s", what, get_request_id(), error)
