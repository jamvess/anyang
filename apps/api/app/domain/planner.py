"""The planner: the study mode for the time left and the one topic to study next
(specs/features/planner/planner.md · ai-orchestration.md §2.5 · learning-model.md §6).

Code decides, the LLM speaks (CLAUDE.md rule 1): the planner returns a mode, a topic and a
``reason_code``; the tutor room turns the code into a sentence. Pure functions: every
threshold comes from ``cfg`` (config/learning.yaml); the caller reads the topics and stores the
decision.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import Literal
from uuid import UUID

from app.domain.bkt import Level, Mode, update_mastery
from app.settings import BktConfig, LearningConfig

ReasonCode = Literal[
    "continue_topic",
    "next_in_order",
    "prerequisite_first",
    "triage_focus",
    "final_review",
    "all_passed",
    "no_topic",
    "self_rating_check",
    "review_due",
    # park-return.md §2.3 (TM-19): a prerequisite pushed by a Park, a parked topic back after
    # its sessions, and every topic waiting in Park
    "park_prerequisite",
    "park_return",
    "all_parked",
]

# Constants of the simulation (spec §10 item 1 (a)), not thresholds of the learning model:
# learning-model.md §6 reports its numbers from 100,000 runs; a fixed seed makes the mean the
# same on every call. A simulated student who never reaches the threshold stops at the cap.
_SIM_METHOD = "bkt_simulation"  # the only value of planner.problems_per_skill built so far
_SIM_RUNS = 100_000
_SIM_SEED = 0
_SIM_MAX_PROBLEMS = 1_000


@dataclass(frozen=True)
class PlanTopic:
    id: UUID
    name: str
    order_index: int
    stars: int
    prereq_ids: tuple[UUID, ...]
    skills_total: int
    skills_covered: int
    level: Level
    mastery_eff: float
    # planner.md §2.3a (self-rating-stars.md §2.6): the learner's rating 1-5 while no counted
    # attempt came after it, and a passed check of a high rating (goes to the end of the queue)
    self_rating_pending: int | None = None
    self_checked: bool = False
    # review-due.md §2.1: `topic_progress.next_review_at`, the day of the booked review round
    next_review_at: date | None = None
    # park-return.md §2.2 item 3: the sessions of the prep since the topic was parked (None: not
    # parked), and whether the Park came from a prerequisite error
    parked_sessions: int | None = None
    parked_for_prerequisite: bool = False


def _done(t: PlanTopic) -> bool:
    """Passed, or a high self-rating whose check was answered right (§2.3a item 3)."""
    return t.level == "passed" or t.self_checked


def _waiting(t: PlanTopic, cfg: LearningConfig | None) -> bool:
    """Parked, and fewer sessions since than `park.return_after_sessions` (park-return.md §2.2
    item 4); without ``cfg`` there is no Park rule."""
    return (
        cfg is not None
        and t.parked_sessions is not None
        and t.parked_sessions < cfg.park.return_after_sessions
    )


@dataclass(frozen=True)
class PlanFacts:
    days_left: int
    daily_minutes: float | None
    minutes_per_problem: float | None
    current_topic_id: UUID | None
    # review-due.md §2.1: today in Bangkok (None: no review is due) and the review problems the
    # session already gave
    today: date | None = None
    review_problems_used: int = 0


@dataclass(frozen=True)
class Choice:
    topic_id: UUID | None
    reason_code: ReasonCode
    reason_topic_id: UUID | None = None


@dataclass(frozen=True)
class PlannerDecision:
    """One topic and why; never the whole queue (TM-02 · spec §2.4)."""

    mode: Mode
    mode_changed: bool
    need_minutes: float
    available_minutes: float
    ratio: float | None
    topic_id: UUID | None
    reason_code: ReasonCode
    reason_topic_id: UUID | None


# --- §2.2 · mode --------------------------------------------------------------------------------


def problems_per_skill(cfg: LearningConfig) -> float:
    """Mean problems a simulated student needs before BKT mastery reaches the threshold."""
    method = cfg.planner.problems_per_skill
    if method != _SIM_METHOD:
        raise ValueError(f"planner.problems_per_skill: unknown method {method!r}")
    return _simulate(cfg.bkt)


@lru_cache(maxsize=8)
def _simulate(bkt: BktConfig) -> float:
    """``BktConfig`` is frozen, so the cache key is its values."""
    rng = random.Random(_SIM_SEED)
    total = 0
    for _ in range(_SIM_RUNS):
        knows = rng.random() < bkt.p_init
        estimate = bkt.p_init
        problems = 0
        while estimate < bkt.mastery_threshold and problems < _SIM_MAX_PROBLEMS:
            correct = rng.random() < ((1 - bkt.p_slip) if knows else bkt.p_guess)
            estimate = update_mastery(estimate, correct, bkt)
            knows = knows or rng.random() < bkt.p_transit
            problems += 1
        total += problems
    return total / _SIM_RUNS


def choose_mode(ratio: float | None, days_left: int, cfg: LearningConfig) -> Mode:
    """Spec §2.2 item 5: the first rule that matches wins; ``ratio`` None = no time left."""
    p = cfg.planner
    if days_left <= p.final_mode_days_left:
        return "final"
    if days_left <= p.triage_days_left or (ratio is not None and ratio > p.triage_ratio):
        return "triage"
    if ratio is not None and ratio > p.tight_ratio:
        return "tight"
    return "normal"


def _need_minutes(topics: Sequence[PlanTopic], minutes_per_problem: float, pps: float) -> float:
    open_skills = sum(
        max(t.skills_total - t.skills_covered, 1)
        for t in topics
        if t.stars >= 1 and t.level != "passed"
    )
    return open_skills * pps * minutes_per_problem


# --- §2.3 · next topic --------------------------------------------------------------------------


def _candidates(topics: Sequence[PlanTopic], mode: Mode) -> list[PlanTopic]:
    """Spec §2.3 item 1, in study order."""
    ordered = sorted((t for t in topics if t.stars >= 1), key=lambda t: t.order_index)
    if mode == "tight":
        return [t for t in ordered if t.stars >= 2] + [t for t in ordered if t.stars == 1]
    if mode == "triage":
        return [
            t
            for t in ordered
            if t.stars >= 3 or (t.stars == 2 and t.level in ("not_started", "weak"))
        ]
    if mode == "final":
        return [t for t in ordered if t.stars >= 3]
    return ordered


def _prerequisite(
    chosen: PlanTopic, topics: Sequence[PlanTopic], waiting: frozenset[UUID] = frozenset()
) -> PlanTopic:
    """Spec §2.3 item 5: follow open prerequisites down to one whose own are all passed; a
    topic waiting in Park is never one of them (park-return.md §2.3 items 3, 6)."""
    by_id = {t.id: t for t in topics}
    seen = {chosen.id}
    current = chosen
    while True:
        open_prereqs = [
            by_id[i]
            for i in current.prereq_ids
            if i in by_id
            and i not in seen
            and i not in waiting
            and by_id[i].stars >= 1
            and not _done(by_id[i])
        ]
        if not open_prereqs:
            return current
        current = min(open_prereqs, key=lambda t: t.order_index)
        seen.add(current.id)


def next_topic(
    topics: Sequence[PlanTopic],
    mode: Mode,
    current_topic_id: UUID | None,
    cfg: LearningConfig | None = None,
) -> Choice:
    """``cfg`` gives the check of a high self-rating (§2.3a item 2) and the Park rules
    (park-return.md §2.3); without it neither."""
    starred = [t for t in topics if t.stars >= 1]
    if not starred:
        return Choice(None, "no_topic")

    in_mode = _candidates(topics, mode)
    waiting = frozenset(t.id for t in topics if _waiting(t, cfg))
    candidates = [t for t in in_mode if t.id not in waiting]  # park-return.md §2.3 item 1
    if not candidates:  # the mode cuts every topic: normal's queue (spec §2.3 item 1)
        if mode != "normal":
            return next_topic(topics, "normal", current_topic_id, cfg)
        return Choice(None, "all_parked")  # every starred topic waits in Park
    # §2.3a item 1: low self-ratings first; unrated or practised counts as ★ (stable sort).
    # Tight mode keeps its ★-importance-last groups and sorts inside each one.
    candidates.sort(key=lambda t: (mode == "tight" and t.stars < 2, t.self_rating_pending or 1))

    for t in candidates:
        # A parked topic comes back by the Park rules only, or a Start would clear its Park
        # before its prerequisites are pushed (park-return.md §2.3 item 2 · self-review).
        parked = cfg is not None and t.parked_sessions is not None
        if t.id == current_topic_id and not _done(t) and not parked:
            return Choice(t.id, "continue_topic")

    if mode == "final":  # no Park rule: final reviews its ★★★ topics (park-return.md §2.3 item 4)
        weakest = min(candidates, key=lambda t: (t.mastery_eff, t.order_index))
        return Choice(weakest.id, "final_review")

    if cfg is not None:  # park-return.md §2.3 items 3 and 5 (ai-orchestration §2.5.3 items 3-4)
        pushed = _pushed_prerequisite(in_mode, topics, waiting)
        if pushed is not None:
            return pushed
        back = next((t for t in candidates if t.parked_sessions is not None and not _done(t)), None)
        if back is not None:
            return Choice(back.id, "park_return")

    first_open = next((t for t in candidates if not _done(t)), None)
    if first_open is not None:
        start = _prerequisite(first_open, topics, waiting)
        if start.id != first_open.id:
            return Choice(start.id, "prerequisite_first", first_open.id)
        rating = first_open.self_rating_pending
        check_from = None if cfg is None else cfg.planner.self_rating_check_from_stars
        if rating is not None and check_from is not None and rating >= check_from:
            return Choice(first_open.id, "self_rating_check")
        return Choice(first_open.id, "triage_focus" if mode == "triage" else "next_in_order")

    weakest = min(candidates, key=lambda t: (t.mastery_eff, t.order_index))
    return Choice(weakest.id, "all_passed")


def _pushed_prerequisite(
    in_mode: Sequence[PlanTopic], topics: Sequence[PlanTopic], waiting: frozenset[UUID]
) -> Choice | None:
    """park-return.md §2.3 item 3 (ai-orchestration §2.5.3 item 3): the open prerequisite of
    the first topic in order that was parked for a prerequisite error, while it is parked."""
    parked = sorted(
        (t for t in in_mode if t.parked_sessions is not None and t.parked_for_prerequisite),
        key=lambda t: t.order_index,
    )
    for topic in parked:
        start = _prerequisite(topic, topics, waiting)
        if start.id != topic.id:
            return Choice(start.id, "park_prerequisite", topic.id)
    return None


# --- review-due.md §2.2 · a topic due for review comes first ------------------------------------


def due_review(
    topics: Sequence[PlanTopic], facts: PlanFacts, mode: Mode, cfg: LearningConfig
) -> Choice | None:
    """The passed topic whose review round is the oldest due, while the session has review
    slots left (ai-orchestration §2.5.3 item 1); None otherwise. Triage reviews ★★★ topics only;
    final has no review: it reviews every ★★★ topic already (review-due.md §10 item 1). The open
    topic the review comes before is kept as ``reason_topic_id``, so the room finishes it after
    the reviews (AC-19 · ai-orchestration §2.5.3 item 2)."""
    today = facts.today
    if (
        today is None
        or mode == "final"
        or facts.review_problems_used >= cfg.spacing.review_slots_at_session_start
    ):
        return None
    least_stars = 3 if mode == "triage" else 1
    due = [
        t
        for t in topics
        if t.stars >= least_stars
        and t.level == "passed"
        and t.next_review_at is not None
        and t.next_review_at <= today
    ]
    if not due:
        return None
    first = min(due, key=lambda t: (t.next_review_at or today, t.order_index))
    return Choice(first.id, "review_due", facts.current_topic_id)


# --- §2.4 · the decision ------------------------------------------------------------------------


def _estimate(
    topics: Sequence[PlanTopic], facts: PlanFacts, cfg: LearningConfig
) -> tuple[float, float, float | None]:
    """§2.2 items 1-4: need, available and their ratio (None when available is 0)."""
    p = cfg.planner
    minutes_per_problem = (
        p.default_minutes_per_problem
        if facts.minutes_per_problem is None
        else facts.minutes_per_problem
    )
    daily = p.default_daily_minutes if facts.daily_minutes is None else facts.daily_minutes
    need = _need_minutes(topics, minutes_per_problem, problems_per_skill(cfg))
    available = facts.days_left * daily
    return need, available, (need / available if available > 0 else None)


def _decision(
    topics: Sequence[PlanTopic],
    facts: PlanFacts,
    mode: Mode,
    mode_changed: bool,
    estimate: tuple[float, float, float | None],
    cfg: LearningConfig,
) -> PlannerDecision:
    need, available, ratio = estimate
    choice = due_review(topics, facts, mode, cfg) or next_topic(
        topics, mode, facts.current_topic_id, cfg
    )
    return PlannerDecision(
        mode=mode,
        mode_changed=mode_changed,
        need_minutes=need,
        available_minutes=available,
        ratio=ratio,
        topic_id=choice.topic_id,
        reason_code=choice.reason_code,
        reason_topic_id=choice.reason_topic_id,
    )


def plan(
    topics: Sequence[PlanTopic],
    facts: PlanFacts,
    previous_mode: Mode | None,
    cfg: LearningConfig,
) -> PlannerDecision:
    estimate = _estimate(topics, facts, cfg)
    need, _, ratio = estimate
    # No time at all: work left is over every ratio, no work is under all (spec §2.2 item 4).
    mode_ratio = ratio if ratio is not None else (math.inf if need > 0 else 0.0)
    mode = choose_mode(mode_ratio, facts.days_left, cfg)
    changed = previous_mode is not None and previous_mode != mode
    return _decision(topics, facts, mode, changed, estimate, cfg)


def plan_in_mode(
    topics: Sequence[PlanTopic], facts: PlanFacts, mode: Mode, cfg: LearningConfig
) -> PlannerDecision:
    """The next topic inside a session, in the mode the session opened with: the mode is told
    once when the room opens and changes only at the next opening (planner-room.md §2.3 item 2
    · ai-orchestration §2.5.2). Need and available are computed as usual, to be recorded."""
    return _decision(topics, facts, mode, False, _estimate(topics, facts, cfg), cfg)
