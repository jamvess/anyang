"""The planner with self-ratings (specs/features/planner/self-rating-stars.md §2.6 ·
planner.md §2.3a · AC-25 to AC-29 · TM-01).

Through `plan(...)` because the check threshold comes from cfg. The facts give plenty of time,
so the mode is normal unless a test says otherwise. No literal thresholds.

Interfaces these tests expect (to be built by /implement-feature), in app/domain/planner.py:
- `PlanTopic` gains `self_rating_pending: int | None = None` and `self_checked: bool = False`
  (defaults keep every older test as it is · AC-29)
- `ReasonCode` gains `"self_rating_check"`
"""

import uuid

import pytest

from app.domain.planner import PlanFacts, PlanTopic, plan
from app.settings import LearningConfig, get_settings

ROOMY = PlanFacts(days_left=60, daily_minutes=600, minutes_per_problem=1, current_topic_id=None)


@pytest.fixture
def cfg() -> LearningConfig:
    return get_settings().learning


def tid(n: int) -> uuid.UUID:
    return uuid.UUID(int=n)


def topic(
    n: int,
    rating: int | None = None,
    checked: bool = False,
    level: str = "not_started",
    prereqs: tuple[int, ...] = (),
    mastery: float = 0.3,
) -> PlanTopic:
    return PlanTopic(
        id=tid(n),
        name=f"หัวข้อ {n}",
        order_index=n,
        stars=3,  # importance; the same for all, so only the self-rating orders them
        prereq_ids=tuple(tid(p) for p in prereqs),
        skills_total=1,
        skills_covered=0,
        level=level,
        mastery_eff=mastery,
        self_rating_pending=rating,
        self_checked=checked,
    )


def chosen(topics, cfg, facts=ROOMY):
    decision = plan(topics, facts, None, cfg)
    assert decision.mode == "normal"
    return decision.topic_id, decision.reason_code


def test_TM01_pending_self_rating_orders_low_first(cfg: LearningConfig) -> None:
    # AC-25: pending 3, 1, unrated, 2 → ★ (topic 2), unrated = ★ (topic 3), ★★ (4), ★★★ (1)
    check_from = cfg.planner.self_rating_check_from_stars
    assert check_from > 3, "the test needs rating 3 below the check"
    topics = [topic(1, 3), topic(2, 1), topic(3), topic(4, 2)]
    assert chosen(topics, cfg) == (tid(2), "next_in_order")

    def without(*ns):
        return [t for t in topics if t.id not in {tid(n) for n in ns}]

    assert chosen(without(2), cfg)[0] == tid(3)
    assert chosen(without(2, 3), cfg)[0] == tid(4)
    assert chosen(without(2, 3, 4), cfg)[0] == tid(1)


@pytest.mark.parametrize(("offset", "reason"), [(-1, "next_in_order"), (0, "self_rating_check")])
def test_TM01_high_self_rating_gets_check(cfg: LearningConfig, offset: int, reason: str) -> None:
    # AC-26: boundary of planner.self_rating_check_from_stars
    rating = cfg.planner.self_rating_check_from_stars + offset
    assert chosen([topic(1, rating)], cfg) == (tid(1), reason)


def test_TM01_self_checked_topic_goes_last(cfg: LearningConfig) -> None:
    # AC-27: A (checked) comes first in order but B, still open, is chosen
    a = topic(1, checked=True, level="developing", mastery=0.9)
    b = topic(2, level="weak")
    assert chosen([a, b], cfg) == (tid(2), "next_in_order")
    # every other candidate passed → A comes back through all_passed
    b_passed = topic(2, level="passed", mastery=0.99)
    assert chosen([a, b_passed], cfg) == (tid(1), "all_passed")
    # A is a prerequisite of B: a checked topic counts as passed, so B is not sent back to A
    b_needs_a = topic(2, level="weak", prereqs=(1,))
    assert chosen([a, b_needs_a], cfg) == (tid(2), "next_in_order")


def test_TM01_continue_and_prerequisite_beat_self_rating(cfg: LearningConfig) -> None:
    # AC-28: the open topic of the last session and an open prerequisite still win
    low, high = topic(1, 1), topic(2, 3)
    facts = PlanFacts(60, 600, 1, current_topic_id=tid(2))
    assert chosen([low, high], cfg, facts) == (tid(2), "continue_topic")

    prereq = topic(3, 3)  # rated higher than topic 1 but its prerequisite
    needs = topic(1, 1, prereqs=(3,))
    assert chosen([needs, prereq], cfg) == (tid(3), "prerequisite_first")


def test_TM01_no_self_rating_keeps_the_old_order(cfg: LearningConfig) -> None:
    # AC-29: no rating anywhere → the order of planner.md §2.3 (order_index)
    topics = [topic(2), topic(1), topic(3)]
    assert chosen(topics, cfg) == (tid(1), "next_in_order")
