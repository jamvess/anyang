"""Opening the room with a token when the prep has topics: progress card from the database, the
chosen topic and its reason, and a problem whose answer SymPy verified
(specs/features/tutor/room-problems-db.md · ai-orchestration §2.2.2, §2.4.6 · AM-11). The topic
and the mode come from the planner (specs/features/planner/planner-room.md · TM-01, TM-18).

Code chooses the topic, the difficulty and whether the answer is right; the model writes the
problem and the greeting (CLAUDE.md rules 1, 4). Store calls run in the thread pool: the
Supabase client blocks.
"""

import logging
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import aclosing
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from typing import cast
from uuid import UUID

from starlette.concurrency import run_in_threadpool

from app.ai.call_context import AICallContext
from app.ai.gateway import AIRateLimitedError, Gateway
from app.auth import AuthContext
from app.db.errors import DbUnavailableError
from app.db.planner import LatestDecision, PlannerInputs, PlannerRepository
from app.db.room import PrepRecord, RoomRepository, SessionRecord
from app.db.room_problems import ProblemRecord, ProblemRepository, ProgressFacts
from app.domain.bkt import (
    Level,
    Mode,
    ReadinessTopic,
    TopicProgress,
    level,
    mastery_eff,
    readiness,
    target_difficulty,
)
from app.domain.planner import PlanFacts, PlannerDecision, PlanTopic, plan, plan_in_mode
from app.domain.room import (
    MODE_TEXTS,
    TopicFacts,
    focus_text,
    poses_a_problem,
    same_problem,
    text_latex_of,
)
from app.domain.self_rating import (
    SelfReadinessTopic,
    is_pending,
    is_shown,
    mastery_stars,
    self_readiness,
    start_mastery,
)
from app.domain.stage_machine import ProblemSpec, Start, next_step
from app.math.sympy_service import check_lines
from app.models.room import (
    DoneEvent,
    ProblemEvent,
    ProgressCardEvent,
    ProgressTopic,
    SessionEvent,
    TokenEvent,
)
from app.models.tutor_ai import GenerateProblemResult
from app.services import room_stages
from app.services.room_db import save_problem_card, save_tutor
from app.services.room_opening import greeting_events, topic_lines
from app.services.tutor_turn import Event, answer_guard, call_scope
from app.settings import LearningConfig, get_settings

log = logging.getLogger(__name__)

# The mode before any decision of the prep, or when it cannot be read (planner.md §11 item 1 ·
# planner-room.md §2.5).
DEFAULT_MODE: Mode = "normal"
# What the checker grades (spec §2.3 item 2).
ANSWER_FORMATS = "expression, factored, equation"
NONE = "none"  # the prompts' word for "nothing"


def usable_topics(topics: Sequence[TopicFacts]) -> list[TopicFacts]:
    """Spec §2.1: every topic that is not excluded, before or after the scope is confirmed.
    None of them has a star yet (stars not computed) → [] so the room opens as before (§2.2
    item 3 · self-review PR #131)."""
    usable = [t for t in topics if t.status != "excluded"]
    return usable if any((t.importance or 0) >= 1 for t in usable) else []


def stored_progress(row: ProgressFacts | None, cfg: LearningConfig) -> TopicProgress:
    """A `topic_progress` row as practice wrote it; no row = not started at `bkt.p_init`. The
    card, its level and readiness read this, never a self-rating (self-rating-stars.md §2.2)."""
    if row is None:
        return TopicProgress(cfg.bkt.p_init, 0, 0)
    return TopicProgress(row.mastery, row.attempts_n, row.d_max)


def progress_state(row: ProgressFacts | None, cfg: LearningConfig) -> TopicProgress:
    """Where BKT starts for the next counted attempt: the stored row, except that a pending
    self-rating replaces its mastery (self-rating-stars.md §2.2)."""
    state = stored_progress(row, cfg)
    if row is None or not is_pending(row.self_rated_at, row.last_seen_at):
        return state
    return replace(state, mastery=start_mastery(row.mastery, row.self_rating, True, cfg))


def session_target(stars: int, mode: Mode, cfg: LearningConfig) -> int | None:
    """The target difficulty of a topic in the session's mode; a topic the mode skips (★ in
    triage) was chosen from normal's queue, so it is measured at normal's target
    (planner-room.md §2.2 item 2, §2.5 · self-review)."""
    target = target_difficulty(stars, mode, cfg)
    return target if target is not None else target_difficulty(stars, DEFAULT_MODE, cfg)


def topic_level(
    state: TopicProgress,
    stars: int,
    cfg: LearningConfig,
    mode: Mode = DEFAULT_MODE,
    covered: bool = True,
) -> str:
    """The level of the card and of `topic_progress.level` (topic-progress-db.md §2.2 item 3) in
    the mode of the session (planner-room.md §2.5); ``covered``: the skills the Done rule asks
    for (stage-room.md §2.2 item 2), true when they could not be read."""
    return level(state, session_target(stars, mode, cfg), covered, cfg)


def _card(
    topics: list[TopicFacts],
    progress: list[ProgressFacts],
    days: int,
    mode: Mode,
    covered: Mapping[UUID, bool] | None = None,
) -> tuple[ProgressCardEvent, dict[UUID, str]]:
    """The progress card from the database (spec §2.2 item 2) in the session's mode, and each
    topic's level for the greeting; ``covered`` as in `plan_topics`."""
    covered = covered or {}
    cfg = get_settings().learning
    rows = {p.topic_id: p for p in progress}
    card_topics, weights, self_weights, levels = [], [], [], {}
    for topic in topics:
        stars = topic.importance or 0
        row = rows.get(topic.id)
        state = stored_progress(row, cfg)
        d_target = session_target(stars, mode, cfg)
        this_level = (
            topic_level(state, stars, cfg, mode, covered.get(topic.id, True))
            if row
            else "not_started"
        )
        levels[topic.id] = this_level
        eff = mastery_eff(state.mastery, state.d_max, d_target, cfg)
        rating = row.self_rating if row else None
        shown = row is not None and is_shown(
            row.self_rated_at, row.self_checked_at, row.last_seen_at
        )
        card_topics.append(
            ProgressTopic(
                id=str(topic.id),
                name=topic.name,
                mastery_stars=mastery_stars(state.attempts, eff, this_level, rating, shown, cfg),
                importance=stars,
                level=this_level,
                review_due=False,
                origin=topic.origin,
            )
        )
        weights.append(ReadinessTopic(stars, topic.signal_r, eff, state.attempts))
        self_weights.append(SelfReadinessTopic(stars, topic.signal_r, rating))
    card = ProgressCardEvent(
        days_left=days,
        passed=sum(1 for lv in levels.values() if lv == "passed"),
        total=len(topics),
        readiness=readiness(weights, cfg),
        self_readiness=self_readiness(self_weights, cfg),
        topics=card_topics,
    )
    return card, levels


def plan_topics(
    topics: list[TopicFacts],
    progress: list[ProgressFacts],
    skills: dict[UUID, int],
    mode: Mode,
    cfg: LearningConfig,
    covered: Mapping[UUID, bool] | None = None,
    parked: Mapping[UUID, int] | None = None,
) -> tuple[PlanTopic, ...]:
    """planner-room.md §2.1 item 1: the planner's view of each topic, with the level and
    `mastery_eff` of the card in ``mode`` (the previous decision's · planner.md §11 item 1).
    ``covered``: whether a topic's skills are covered (stage-room.md §2.2 item 2); a topic not in
    it counts as covered. ``parked``: the sessions since each parked topic's Park
    (park-return.md §2.2 item 3); a topic not in it is not parked."""
    covered = covered or {}
    parked = parked or {}
    rows = {p.topic_id: p for p in progress}
    least = cfg.done.min_independent_correct_per_skill
    out = []
    for topic in topics:
        stars = topic.importance or 0
        row = rows.get(topic.id)
        state = stored_progress(row, cfg)
        this_level = (
            topic_level(state, stars, cfg, mode, covered.get(topic.id, True))
            if row
            else "not_started"
        )
        eff = mastery_eff(state.mastery, state.d_max, session_target(stars, mode, cfg), cfg)
        skills_covered = sum(1 for n in row.skill_coverage.values() if n >= least) if row else 0
        pending = row is not None and is_pending(row.self_rated_at, row.last_seen_at)
        checked = (
            row is not None
            and row.self_checked_at is not None
            and (row.last_seen_at is None or row.self_checked_at >= row.last_seen_at)
        )
        out.append(
            PlanTopic(
                id=topic.id,
                name=topic.name,
                order_index=topic.order_index,
                stars=stars,
                prereq_ids=topic.prereq_ids,
                skills_total=skills.get(topic.id, 0),
                skills_covered=skills_covered,
                level=cast(Level, this_level),  # topic_level gives a Level
                mastery_eff=eff,
                self_rating_pending=row.self_rating if row is not None and pending else None,
                self_checked=checked,
                next_review_at=row.next_review_at if row is not None else None,  # review-due §2.3
                parked_sessions=parked.get(topic.id),
                parked_for_prerequisite=(
                    topic.id in parked and row is not None and row.parked_reason == "prerequisite"
                ),
            )
        )
    return tuple(out)


@dataclass(frozen=True)
class Chosen:
    """What the planner chose, with the topics it names (planner-room.md §2.2-2.3)."""

    decision: PlannerDecision
    topic: TopicFacts | None
    reason_topic: TopicFacts | None
    inputs: PlannerInputs
    # False when a session could not read its own row: the decision is not saved, so a short
    # database error never replaces the mode the user was told (planner-room.md §2.3 item 4).
    save: bool = True
    # whether each topic that could pass has its skills covered (stage-room.md §2.2 item 2)
    covered: Mapping[UUID, bool] = field(default_factory=dict)
    # the progress rows the planner read, by topic
    rows: Mapping[UUID, ProgressFacts] = field(default_factory=dict)

    def level_of(self, topic: TopicFacts) -> Level:
        """The topic's level in the mode just decided, as the card and the saved row will show
        it (stage-room.md §2.3 item 3a): the planner's input uses the previous mode, so a
        new mode can turn a passed topic back to developing (self-review)."""
        row = self.rows.get(topic.id)
        if row is None:
            return "not_started"
        cfg = get_settings().learning
        state = stored_progress(row, cfg)
        found = topic_level(
            state, topic.importance or 0, cfg, self.decision.mode, self.covered.get(topic.id, True)
        )
        return cast(Level, found)  # topic_level gives a Level


async def read_decision(
    planner: PlannerRepository | None, prep_id: UUID, session_id: UUID | None = None
) -> tuple[LatestDecision | None, bool]:
    """The newest decision of the prep, or of the session when given (planner-room.md §2.3
    item 2), and whether it could be read; none without a repository (§2.6 item 1)."""
    if planner is None:
        return None, True
    try:
        if session_id is None:
            return await run_in_threadpool(planner.latest_decision, prep_id), True
        return await run_in_threadpool(planner.latest_decision, prep_id, session_id), True
    except DbUnavailableError as error:
        log.warning("planner_decisions: %s", error)
        return None, False


async def latest_decision(
    planner: PlannerRepository | None, prep_id: UUID, session_id: UUID | None = None
) -> LatestDecision | None:
    """`read_decision` without whether it was read: a failed read gives none (§2.6 item 1)."""
    latest, _ = await read_decision(planner, prep_id, session_id)
    return latest


async def save_decision(
    planner: PlannerRepository | None, session_id: UUID, prep_id: UUID, chosen: Chosen
) -> None:
    """One `planner_decisions` row per decision (planner-room.md §2.2 item 4, §2.3 item 3); a
    failed insert is logged and the room goes on (§2.6 item 3)."""
    if planner is None or not chosen.save:
        return
    try:
        await run_in_threadpool(
            planner.record_decision, session_id, prep_id, chosen.decision, chosen.inputs
        )
    except DbUnavailableError as error:
        log.warning("record planner decision: %s", error)


async def review_problems_used(problems: ProblemRepository, session_id: UUID) -> int:
    """The session's review problems (review-due.md §2.3 item 1); a count that cannot be read
    uses every slot, so a session never gets more reviews than its slots (§2.3 item 2)."""
    try:
        return await run_in_threadpool(problems.review_problems, session_id)
    except DbUnavailableError as error:
        log.warning("review problems: %s", error)
        return get_settings().learning.spacing.review_slots_at_session_start


async def choose(
    problems: ProblemRepository,
    planner: PlannerRepository | None,
    prep: PrepRecord,
    session_id: UUID,
    topics: list[TopicFacts],
    progress: list[ProgressFacts],
    days: int,
    *,
    in_session: bool,
    progress_read: bool = True,
    today: date | None = None,
    excluded: frozenset[UUID] = frozenset(),
) -> Chosen:
    """planner-room.md §2.1-2.3: read the planner's input and decide; the caller saves it with
    `save_decision` (after the greeting at the opening · §2.2 item 4). Inside a
    session (``in_session``) the mode of the session's own latest decision is kept (§2.3 item
    2); at the opening a failed read (``progress_read`` false, or the skills) keeps the previous
    mode, so a database error is never told as a new mode (§2.2 item 5a). Topics in
    ``excluded`` (a Start that gave no problem in this request · stage-room.md §2.3 item 4) are
    not given to the planner; a parked topic is, with its sessions since the Park, and the
    planner decides (park-return.md §2.2-2.3)."""
    cfg = get_settings().learning
    latest, read = await read_decision(planner, prep.id, session_id if in_session else None)
    previous: Mode | None = latest.mode if latest else None
    complete = progress_read
    try:
        skills = await run_in_threadpool(problems.skill_totals, prep.id)
    except DbUnavailableError as error:  # every topic counts as one skill (§2.6 item 2)
        log.warning("topic_skills: %s", error)
        skills, complete = {}, False
    reviews = await review_problems_used(problems, session_id) if in_session else 0
    covered = await room_stages.covered_topics(problems, progress, cfg)
    parked = await room_stages.parked_sessions(planner, prep.id, progress)
    open_topics = [t for t in topics if t.id not in excluded]
    planned = plan_topics(
        open_topics, progress, skills, previous or DEFAULT_MODE, cfg, covered, parked
    )
    inputs = PlannerInputs(
        topics=planned,
        facts=PlanFacts(
            days_left=days,
            daily_minutes=prep.daily_minutes,
            minutes_per_problem=None,  # attempts.seconds_to_answer is not written yet (§10 3)
            current_topic_id=_open_topic(latest, planned),
            today=today,
            review_problems_used=reviews,
        ),
        previous_mode=previous,
    )
    if in_session and previous is not None:
        decision = plan_in_mode(inputs.topics, inputs.facts, previous, cfg)
    elif not in_session and not complete:
        decision = plan_in_mode(inputs.topics, inputs.facts, previous or DEFAULT_MODE, cfg)
    else:
        decision = plan(inputs.topics, inputs.facts, previous, cfg)
    by_id = {t.id: t for t in topics}
    return Chosen(
        decision,
        by_id.get(decision.topic_id) if decision.topic_id else None,
        by_id.get(decision.reason_topic_id) if decision.reason_topic_id else None,
        inputs,
        save=read or not in_session,
        covered=covered,
        rows={p.topic_id: p for p in progress},
    )


def _open_topic(latest: LatestDecision | None, topics: tuple[PlanTopic, ...]) -> UUID | None:
    """`current_topic_id` from the latest decision (planner-room.md §2.1 item 2): after a review
    the topic it reviewed when that is no longer passed (a wrong review · review-due.md AC-14),
    otherwise the open topic the review came before (AC-19)."""
    if latest is None:
        return None
    levels = {t.id: t.level for t in topics}
    reviewed = latest.review_topic_id
    if reviewed is not None and reviewed in levels and levels[reviewed] != "passed":
        return reviewed
    return latest.topic_id


def chosen_focus(chosen: Chosen, levels: dict[UUID, str]) -> str:
    """`focus` of the greeting (planner-room.md §2.4)."""
    decision = chosen.decision
    if chosen.topic is None:
        return NONE
    return focus_text(
        chosen.topic,
        levels[chosen.topic.id],
        decision.reason_code,
        reason_topic=chosen.reason_topic.name if chosen.reason_topic else None,
        new_mode=decision.mode if decision.mode_changed else None,
    )


async def opening_events(
    gateway: Gateway,
    repo: RoomRepository,
    problems: ProblemRepository,
    planner: PlannerRepository | None,
    auth: AuthContext,
    prep: PrepRecord,
    session: SessionRecord,
    topics: list[TopicFacts],
    days: int,
    fallback_greeting: str,
    today: date | None = None,
    now: datetime | None = None,
    voice: Mapping[str, str] | None = None,
) -> AsyncIterator[Event]:
    """Spec §2.2: session → progress_card → greeting → problem → done. The planner decides
    before the card, which shows the session's mode (planner-room.md §2.2); the problem of its
    topic comes from the topic's stage (stage-room.md §2.3). ``voice`` is the persona the
    greeting speaks in (tutor-persona-prompts.md §2.2)."""
    yield "session", SessionEvent(session_id=session.id)
    progress_read = True
    try:
        progress = await run_in_threadpool(problems.list_progress, prep.id)
    except DbUnavailableError:
        progress, progress_read = [], False
    call_context = AICallContext(auth.tenant_id, auth.user_id, session.id)
    excluded: frozenset[UUID] = frozenset()
    while True:  # a topic whose stage gives no problem is planned without (stage-room §2.3 4)
        chosen = await choose(
            problems,
            planner,
            prep,
            session.id,
            topics,
            progress,
            days,
            in_session=False,
            progress_read=progress_read,
            today=today,
            excluded=excluded,
        )
        found = None
        if chosen.topic is not None:
            found = await _problem_of(
                gateway, problems, planner, auth, prep.id, session.id, chosen, call_context, now
            )
        if found is not _NEXT_TOPIC or chosen.topic is None:
            break
        excluded = excluded | {chosen.topic.id}
    mode = chosen.decision.mode
    card, levels = _card(topics, progress, days, mode, chosen.covered)
    yield "progress_card", card

    problem: ProblemRecord | None = None
    card_latex = ""
    if isinstance(found, tuple):
        problem, card_latex = found

    facts = {
        **(voice or {}),
        "days_left": str(card.days_left),
        "readiness": f"{round(card.readiness * 100)}%",
        "topics": topic_lines(card),
        "problem": problem.text if problem else NONE,  # never the answer (AM-13)
        "focus": chosen_focus(chosen, levels),
    }
    if chosen.decision.mode_changed:  # the template also tells a new mode (§2.2 item 5)
        fallback_greeting = f"{fallback_greeting} {MODE_TEXTS[mode]}"
    guard = answer_guard(problem) if problem else None
    said: list[str] = []
    # Closed with the stream: a client that leaves also closes the model's stream.
    async with aclosing(
        greeting_events(gateway, facts, fallback_greeting, said, call_context, guard)
    ) as greeting:
        async for event in greeting:
            yield event
    # Saved once the greeting has been sent: a user who leaves before it ends is told a new mode
    # again at the next opening (planner-room.md §2.2 item 4 · TM-18).
    await save_decision(planner, session.id, prep.id, chosen)
    ids = await save_tutor(repo, auth, session, "".join(said))
    if problem is not None:
        problem_card = ProblemEvent(
            problem_id=str(problem.id),
            text_latex=card_latex,
            difficulty=problem.difficulty,
            purpose=problem.purpose,  # type: ignore[arg-type]  # problems.purpose check
        )
        # Saved before it is sent, after the greeting (problem-card-history.md §6 item 1).
        await save_problem_card(repo, auth, session.id, problem_card)
        yield "problem", problem_card
    elif chosen.topic is not None:
        line = get_settings().messages.room.no_problem
        yield "token", TokenEvent(speaker="tutor", text=line)
        ids += await save_tutor(repo, auth, session, line)  # what was sent is saved (§2.2)
    yield "done", DoneEvent(message_ids=ids)


# `_problem_of`: the topic's stage gives no problem (done or parked), so the planner is asked
# again without it (stage-room.md §2.3 item 4, §2.4 item 3).
_NEXT_TOPIC = object()


async def _problem_of(
    gateway: Gateway,
    problems: ProblemRepository,
    planner: PlannerRepository | None,
    auth: AuthContext,
    prep_id: UUID,
    session_id: UUID,
    chosen: Chosen,
    call_context: AICallContext,
    now: datetime | None,
    answered: room_stages.Answered | None = None,
) -> tuple[ProblemRecord, str] | object | None:
    """The problem of the chosen topic (stage-room.md §2.3-2.5): a review as review-due.md says,
    and a passed topic the planner chose by the rule from before the stage machine; the topic
    just answered by the step of its answer; another topic by its stage (`Start`), after its
    open problem. Without the stage machine (no planner repository, or its input
    cannot be read) the rule from before it (room-problems-db.md §2.3)."""
    topic = chosen.topic
    assert topic is not None
    mode = chosen.decision.mode
    by_rule = (gateway, problems, auth, prep_id, session_id, topic, mode, call_context)
    if chosen.decision.reason_code == "review_due":
        return await _problem_for(*by_rule, review=True)
    if chosen.level_of(topic) == "passed":  # all_passed, final_review: no Start (§2.3 3a)
        return await _problem_for(*by_rule)
    if answered is not None and answered.topic_id == topic.id:
        if answered.step is None:  # §2.4 item 5
            return await _problem_for(*by_rule)
        if answered.step.problem is None:
            return _NEXT_TOPIC
        return await _problem_for(*by_rule, spec=answered.step.problem)
    if planner is None:
        return await _problem_for(*by_rule)
    try:
        reused = await run_in_threadpool(problems.open_problem, prep_id, topic.id)
    except DbUnavailableError:
        return None
    if reused is not None:  # §2.3 item 3: shown as it is, the stage stays
        return reused, text_latex_of(reused.text)
    clock = now or datetime.now(UTC)
    level = chosen.level_of(topic)
    state = await room_stages.topic_state(problems, planner, prep_id, topic, level, clock)
    if state is None:
        return await _problem_for(*by_rule)
    seen = chosen.rows.get(topic.id)
    if state.stage == "park" and (seen is None or seen.stage != "park"):
        # The planner chose it without knowing its Park (its rows could not be read): a Start
        # would clear the Park, so the topic is skipped (park-return.md §2.2 item 5 · self-review).
        return _NEXT_TOPIC
    step = next_step(state, Start(user_new=False), mode, get_settings().learning)  # §10 item 4
    await room_stages.save_step(planner, prep_id, session_id, topic.id, step, mode)
    if step.problem is None:
        return _NEXT_TOPIC
    return await _problem_for(*by_rule, spec=step.problem)


async def _problem_for(
    gateway: Gateway,
    problems: ProblemRepository,
    auth: AuthContext,
    prep_id: UUID,
    session_id: UUID,
    topic: TopicFacts,
    mode: Mode,
    call_context: AICallContext,
    *,
    review: bool = False,
    spec: ProblemSpec | None = None,
) -> tuple[ProblemRecord, str] | None:
    """The open problem of the topic, or a new verified one at the target difficulty of the
    session's mode (spec §2.3 · planner-room.md §2.2 item 2), or as the stage machine's ``spec``
    says (stage-room.md §2.5); None when there is none. The second value is the card's LaTeX. A
    ``review`` (review-due.md §2.3 item 3) reuses an open review problem only, and a new one is
    saved with `purpose = 'review'`, which the answer reads to book the next round
    (spaced-review.md §2.2)."""
    try:
        reused = await run_in_threadpool(problems.open_problem, prep_id, topic.id)
    except DbUnavailableError:
        return None
    if reused is not None and (not review or reused.purpose == "review"):
        return reused, text_latex_of(reused.text)
    made = await _generated(
        gateway,
        problems,
        auth,
        prep_id,
        session_id,
        topic,
        mode,
        call_context,
        review=review,
        spec=spec,
    )
    if reused is not None:  # a review left the topic's other open problem, made or not (§2.3 3)
        await _close_unshown(problems, reused)
    return made


async def _generated(
    gateway: Gateway,
    problems: ProblemRepository,
    auth: AuthContext,
    prep_id: UUID,
    session_id: UUID,
    topic: TopicFacts,
    mode: Mode,
    call_context: AICallContext,
    *,
    review: bool,
    spec: ProblemSpec | None = None,
) -> tuple[ProblemRecord, str] | None:
    """A new verified problem of the topic at the target difficulty of ``mode``, or of the
    stage machine's ``spec`` (its skill only, its difficulty and purpose · stage-room.md §2.5),
    saved; None when it cannot be made (room-problems-db.md §2.3)."""
    cfg = get_settings().learning
    if spec is not None:
        difficulty: int | None = spec.difficulty
    else:
        difficulty = session_target(topic.importance or 0, mode, cfg)
    if difficulty is None:  # a skipped topic is never chosen (importance >= 1 · §2.2 item 3)
        return None
    try:
        skills = await run_in_threadpool(problems.list_skills, topic.id)
        if spec is not None:  # the step's skill only (§2.5 item 1); none → "none"
            skills = [s for s in skills if s.id == spec.skill_id]
        limit = cfg.session.grounding_chunks
        chunks = await run_in_threadpool(problems.source_chunks, topic.id, limit)
        avoid = cfg.session.avoid_recent_problems
        previous = await run_in_threadpool(problems.recent_problems, prep_id, topic.id, avoid)
        # The latest problems already say whether the topic has one (self-review PR #133).
        practised = bool(previous) or (
            avoid == 0 and await run_in_threadpool(problems.topic_has_problems, prep_id, topic.id)
        )
    except DbUnavailableError:
        return None
    if spec is not None:
        purpose = spec.purpose
    else:
        purpose = "review" if review else "practice" if practised else "probe"

    keys = {f"s{n}": skill.id for n, skill in enumerate(skills, start=1)}
    values = {
        "topic": topic.name,
        "skills": "\n".join(f"{key}: {skill.name}" for key, skill in zip(keys, skills, strict=True))
        or NONE,
        "source_text": "\n\n".join(chunks) or NONE,
        "difficulty": str(difficulty),
        "answer_formats": ANSWER_FORMATS,
        # v2: the latest problems of the topic, so the next one differs (§2.3 item 2).
        # One line each, as the prompt reads them: a text with a line break stays one problem.
        "previous_problems": "\n".join(f"- {' '.join(p.text.split())}" for p in previous) or NONE,
    }
    for attempt in range(1 + cfg.checker.max_generate_retries):
        try:
            with call_scope(call_context):
                result = await gateway.call("generate_problem", values, GenerateProblemResult)
        except AIRateLimitedError as error:
            # The gateway already waited through its 429 table: trying again now only adds 429s
            # (gateway-rate-limit-backoff.md §2.3).
            log.warning("generate_problem try %d: stop, rate limited: %s", attempt + 1, error)
            return None
        except Exception as error:  # the model or the schema: counts as a try (spec AC-6)
            log.warning("generate_problem try %d failed: %s", attempt + 1, error)
            continue
        if repeated := next((p for p in previous if same_problem(result.text, p.text)), None):
            # Both texts, to calibrate session.avoid_recent_problems (learning.yaml).
            log.warning(
                "generate_problem try %d: %r is the same as problem %s %r",
                attempt + 1,
                result.text,
                repeated.id,
                repeated.text,
            )
            continue
        if not await verified(result):
            log.warning(
                "generate_problem try %d: SymPy does not confirm %r = %r (%s)",
                attempt + 1,
                result.expression,
                result.reference_answer,
                result.answer_format,
            )
            continue
        try:
            saved = await run_in_threadpool(
                lambda result=result: problems.add_problem(
                    tenant_id=auth.tenant_id,
                    session_id=session_id,
                    topic_id=topic.id,
                    skill_id=spec.skill_id if spec else keys.get(result.skill or ""),
                    source="generated",
                    text=result.text,
                    reference_answer=result.reference_answer,
                    solution_steps=result.solution_steps,
                    answer_format=result.answer_format,
                    verified=True,
                    difficulty=difficulty,
                    purpose=purpose,
                )
            )
        except DbUnavailableError:
            return None
        return saved, result.text_latex
    return None


async def _close_unshown(problems: ProblemRepository, left: ProblemRecord) -> None:
    """End the topic's open problem a new review replaced, without an attempt: the room takes
    the newest open problem of the prep as the one awaiting an answer, and this one was not
    shown in the session, whether the review was made or not (review-due.md §2.3 item 3, AC-20,
    AC-21 · self-review)."""
    try:
        await run_in_threadpool(problems.end_problem, left.id)
    except DbUnavailableError as error:
        log.warning("end replaced problem %s: %s", left.id, error)


async def next_problem(
    gateway: Gateway,
    problems: ProblemRepository,
    planner: PlannerRepository | None,
    auth: AuthContext,
    prep: PrepRecord,
    session: SessionRecord,
    days: int,
    call_context: AICallContext,
    today: date | None = None,
    now: datetime | None = None,
    answered: room_stages.Answered | None = None,
) -> tuple[ProblemRecord, str] | None:
    """The problem after one has ended (room-answers-db.md §2.2 item 5): the planner's topic in
    the session's mode, in the current session (planner-room.md §2.3), and its problem by the
    step of the answer or the topic's stage (stage-room.md §2.4 item 3). A topic parked in this
    session waits: the planner leaves it out (park-return.md §2.3 item 1)."""
    try:
        topics = usable_topics(await run_in_threadpool(problems.list_topics, prep.id))
        progress = await run_in_threadpool(problems.list_progress, prep.id)
    except DbUnavailableError:
        return None
    if not topics:  # usable_topics gave []: no planner (planner-room.md §2.1 item 1)
        return None
    excluded: frozenset[UUID] = frozenset()
    while True:
        chosen = await choose(
            problems,
            planner,
            prep,
            session.id,
            topics,
            progress,
            days,
            in_session=True,
            today=today,
            excluded=excluded,
        )
        await save_decision(planner, session.id, prep.id, chosen)
        if chosen.topic is None:
            return None
        found = await _problem_of(
            gateway,
            problems,
            planner,
            auth,
            prep.id,
            session.id,
            chosen,
            call_context,
            now,
            answered,
        )
        if found is not _NEXT_TOPIC:
            return cast(tuple[ProblemRecord, str] | None, found)
        excluded = excluded | {chosen.topic.id}


async def session_mode(planner: PlannerRepository | None, prep_id: UUID, session_id: UUID) -> Mode:
    """The mode of the session: its own latest decision's, else normal (planner-room.md §2.5)."""
    latest = await latest_decision(planner, prep_id, session_id)
    return latest.mode if latest else DEFAULT_MODE


async def verified(result: GenerateProblemResult) -> bool:
    """AM-11 · ai-orchestration §2.4.6: SymPy evaluates `expression` to `reference_answer`; a
    `factored` answer must also be fully factored. An `expression` that is only the answer
    worked out does not count (`poses_a_problem`)."""
    if not poses_a_problem(result.expression, result.reference_answer):
        return False
    check = await check_lines(
        answer_format=result.answer_format,
        reference_answer=result.reference_answer,
        lines=[result.expression],
    )
    if not check.parsed or check.timed_out or check.final_equal is not True:
        return False
    if result.answer_format == "factored":
        form = await check_lines(
            answer_format="factored",
            reference_answer=result.reference_answer,
            lines=[result.reference_answer],
        )
        # The problem must still need factoring: `(x-1)(x+1)x` for `x(x-1)(x+1)` is the answer.
        return form.final_in_form is True and check.final_in_form is False
    return True
