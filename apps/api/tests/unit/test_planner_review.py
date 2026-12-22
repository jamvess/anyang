"""The planner takes topics due for review first (specs/features/planner/review-due.md §2.2 ·
AC-1 to AC-9 · TM-17).

Pure functions, no I/O. The number of review slots comes from config/learning.yaml
(`spacing.review_slots_at_session_start`); modes are given with `plan_in_mode` or come from
`plan` with facts far from every mode boundary.

Interfaces these tests expect (to be built by /implement-feature), in app/domain/planner.py:
- `PlanTopic.next_review_at: date | None = None` (`topic_progress.next_review_at`)
- `PlanFacts.today: date | None = None` (Bangkok) and `PlanFacts.review_problems_used: int = 0`
- `reason_code = "review_due"` with `reason_topic_id = None`
"""

import dataclasses
import json
import uuid
from datetime import date, timedelta

import pytest

from app.db.planner import PlannerInputs, inputs_json
from app.domain.planner import PlanFacts, PlanTopic, plan, plan_in_mode
from app.settings import LearningConfig, get_settings

TODAY = date(2027, 1, 5)


@pytest.fixture
def cfg() -> LearningConfig:
    return get_settings().learning


def tid(n: int) -> uuid.UUID:
    return uuid.UUID(int=n)


def topic(
    n: int,
    stars: int = 3,
    level: str = "not_started",
    due: date | None = None,
    order: int | None = None,
    prereqs: tuple[int, ...] = (),
    rating: int | None = None,
) -> PlanTopic:
    passed = level == "passed"
    return PlanTopic(
        id=tid(n),
        name=f"หัวข้อ {n}",
        order_index=n if order is None else order,
        stars=stars,
        prereq_ids=tuple(tid(p) for p in prereqs),
        skills_total=1,
        skills_covered=1 if passed else 0,
        level=level,  # type: ignore[arg-type]
        mastery_eff=0.99 if passed else 0.3,
        self_rating_pending=rating,
        next_review_at=due,
    )


def facts(
    cfg: LearningConfig, used: int = 0, current: int | None = None, today: date = TODAY
) -> PlanFacts:
    """Far from triage and final by days; the default daily minutes are plenty for a few
    topics, so `plan` decides normal."""
    return PlanFacts(
        days_left=cfg.planner.triage_days_left + 20,
        daily_minutes=None,
        minutes_per_problem=None,
        current_topic_id=None if current is None else tid(current),
        today=today,
        review_problems_used=used,
    )


def picked(decision) -> tuple[uuid.UUID | None, str]:
    return decision.topic_id, decision.reason_code


def slots(cfg: LearningConfig) -> int:
    return cfg.spacing.review_slots_at_session_start


# --- AC-1 · happy path ---------------------------------------------------------------------------


def test_TM17_a_topic_due_for_review_comes_first(cfg: LearningConfig):
    topics = [topic(1), topic(2, level="passed", due=TODAY)]

    decision = plan(topics, facts(cfg), None, cfg)

    assert decision.mode == "normal"
    assert picked(decision) == (tid(2), "review_due")
    assert decision.reason_topic_id is None


# --- AC-2 · the day it is due --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("offset", "expected"),
    [(-1, (tid(2), "review_due")), (0, (tid(2), "review_due")), (1, (tid(1), "next_in_order"))],
    ids=["overdue", "today", "tomorrow"],
)
def test_TM17_a_round_is_due_on_its_day_or_after(cfg: LearningConfig, offset, expected):
    topics = [topic(1), topic(2, level="passed", due=TODAY + timedelta(days=offset))]

    assert picked(plan(topics, facts(cfg), None, cfg)) == expected


# --- AC-3 · review slots of a session ------------------------------------------------------------


@pytest.mark.parametrize(
    ("used_from_slots", "expected"),
    [(-1, (tid(2), "review_due")), (0, (tid(1), "next_in_order")), (1, (tid(1), "next_in_order"))],
    ids=["one slot left", "slots used", "over the slots"],
)
def test_TM17_reviews_stop_when_the_session_used_its_slots(
    cfg: LearningConfig, used_from_slots, expected
):
    assert slots(cfg) >= 1
    topics = [topic(1), topic(2, level="passed", due=TODAY)]

    decision = plan(topics, facts(cfg, used=slots(cfg) + used_from_slots), None, cfg)

    assert picked(decision) == expected


# --- AC-4 · before every other rule --------------------------------------------------------------


def _with_open_topic(cfg: LearningConfig):
    return [topic(1), topic(3, level="developing")], facts(cfg, current=3), "continue_topic"


def _with_prerequisite(cfg: LearningConfig):
    return [topic(1, prereqs=(4,)), topic(4, order=5)], facts(cfg), "prerequisite_first"


def _with_self_rating(cfg: LearningConfig):
    rating = cfg.planner.self_rating_check_from_stars
    return [topic(1, rating=rating)], facts(cfg), "self_rating_check"


@pytest.mark.parametrize(
    "case",
    [_with_open_topic, _with_prerequisite, _with_self_rating],
    ids=["open topic", "prerequisite", "self-rating check"],
)
def test_TM17_a_review_comes_before_the_open_topic_a_prerequisite_and_a_check(
    cfg: LearningConfig, case
):
    others, given, reason_without = case(cfg)
    assert plan(others, given, None, cfg).reason_code == reason_without
    due = topic(2, level="passed", due=TODAY)

    assert picked(plan([*others, due], given, None, cfg)) == (tid(2), "review_due")


# --- AC-5 · several topics due -------------------------------------------------------------------


def test_TM17_the_oldest_round_comes_first_then_the_agreed_order(cfg: LearningConfig):
    later = topic(1, level="passed", due=TODAY)
    older = topic(2, level="passed", due=TODAY - timedelta(days=2))
    assert picked(plan([later, older], facts(cfg), None, cfg)) == (tid(2), "review_due")

    same_day = [topic(3, level="passed", due=TODAY), topic(4, level="passed", due=TODAY, order=1)]
    assert picked(plan(same_day, facts(cfg), None, cfg)) == (tid(4), "review_due")


# --- AC-6 · only passed topics that matter -------------------------------------------------------


@pytest.mark.parametrize(
    ("stars", "level"),
    [(3, "developing"), (0, "passed")],
    ids=["not passed", "zero stars"],
)
def test_TM17_only_a_passed_topic_that_matters_is_due(cfg: LearningConfig, stars, level):
    topics = [topic(1), topic(2, stars=stars, level=level, due=TODAY)]

    assert plan(topics, facts(cfg), None, cfg).reason_code != "review_due"


# --- AC-7 · by mode ------------------------------------------------------------------------------


def test_TM17_tight_reviews_a_one_star_topic(cfg: LearningConfig):
    topics = [
        topic(1, stars=1, level="passed", due=TODAY - timedelta(days=1)),
        topic(2, stars=3, level="passed", due=TODAY),
        topic(3),
    ]

    assert picked(plan_in_mode(topics, facts(cfg), "tight", cfg)) == (tid(1), "review_due")


def test_TM17_triage_reviews_three_star_topics_only(cfg: LearningConfig):
    topics = [
        topic(1, stars=1, level="passed", due=TODAY - timedelta(days=1)),
        topic(2, stars=3, level="passed", due=TODAY),
        topic(3),
    ]
    assert picked(plan_in_mode(topics, facts(cfg), "triage", cfg)) == (tid(2), "review_due")

    two_star = [topic(1, stars=2, level="passed", due=TODAY), topic(3)]
    assert plan_in_mode(two_star, facts(cfg), "triage", cfg).reason_code != "review_due"


def test_TM17_final_reviews_three_star_topics_without_review_due(cfg: LearningConfig):
    topics = [topic(1, stars=3, level="passed", due=TODAY), topic(2, stars=3)]

    assert plan_in_mode(topics, facts(cfg), "final", cfg).reason_code == "final_review"


# --- AC-8 · plan_in_mode --------------------------------------------------------------------------


def test_TM17_plan_in_mode_follows_the_same_rule(cfg: LearningConfig):
    topics = [topic(1), topic(2, level="passed", due=TODAY)]

    decision = plan_in_mode(topics, facts(cfg), "normal", cfg)
    assert picked(decision) == (tid(2), "review_due")
    assert decision.mode_changed is False

    used_up = plan_in_mode(topics, facts(cfg, used=slots(cfg)), "normal", cfg)
    assert picked(used_up) == (tid(1), "next_in_order")


# --- AC-9 · nothing changes without rounds -------------------------------------------------------


@pytest.mark.parametrize("current", [None, 3])
def test_TM17_without_rounds_the_decision_is_the_one_before(cfg: LearningConfig, current):
    topics = [topic(1), topic(2, level="passed"), topic(3, level="developing")]
    before = PlanFacts(
        days_left=cfg.planner.triage_days_left + 20,
        daily_minutes=None,
        minutes_per_problem=None,
        current_topic_id=None if current is None else tid(current),
    )
    now = dataclasses.replace(before, today=TODAY, review_problems_used=0)

    assert plan(topics, now, None, cfg) == plan(topics, before, None, cfg)


# --- the decision's inputs keep the days (review-due.md §2.3 item 5 · Jam ok 2026-12-21) --------


def test_TM17_planner_inputs_keep_days_as_iso_text(cfg: LearningConfig):
    due = topic(2, level="passed", due=TODAY)

    out = inputs_json(PlannerInputs((due,), facts(cfg, used=1), None))

    assert out["topics"][0]["next_review_at"] == TODAY.isoformat()
    assert out["facts"]["today"] == TODAY.isoformat()
    assert out["facts"]["review_problems_used"] == 1
    json.dumps(out)  # what the insert sends
