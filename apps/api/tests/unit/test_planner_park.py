"""The planner and Park (specs/features/tutor/park-return.md §2.3 · AC-1 to AC-11 · TM-19,
TM-01, SM-02, TM-17).

Pure functions, no I/O. `N` is `park.return_after_sessions` from config/learning.yaml; every
boundary is built from it.

Interface these tests expect (to be built by /implement-feature), in app/domain/planner.py:
- `PlanTopic.parked_sessions: int | None = None` (sessions since the topic was parked; None =
  not parked) and `PlanTopic.parked_for_prerequisite: bool = False`
- `next_topic(..., cfg)` and `plan(...)` follow spec §2.3; new reason codes `park_prerequisite`,
  `park_return`, `all_parked`
"""

import dataclasses
import uuid
from datetime import date, timedelta

import pytest

from app.domain.planner import PlanFacts, PlanTopic, next_topic, plan
from app.settings import LearningConfig, get_settings

TODAY = date(2026, 12, 24)


@pytest.fixture
def cfg() -> LearningConfig:
    return get_settings().learning


def tid(n: int) -> uuid.UUID:
    return uuid.UUID(int=n)


def back(cfg: LearningConfig) -> int:
    """N: the sessions after which a parked topic comes back."""
    return cfg.park.return_after_sessions


def topic(
    n: int,
    stars: int = 3,
    level: str = "not_started",
    mastery: float = 0.3,
    prereqs: tuple[int, ...] = (),
    parked: int | None = None,
    for_prerequisite: bool = False,
    **more,
) -> PlanTopic:
    """Topic n, studied in order n; ``parked`` = sessions since it was parked."""
    return PlanTopic(
        id=tid(n),
        name=f"หัวข้อ {n}",
        order_index=n,
        stars=stars,
        prereq_ids=tuple(tid(p) for p in prereqs),
        skills_total=1,
        skills_covered=0,
        level=level,
        mastery_eff=mastery,
        parked_sessions=parked,
        parked_for_prerequisite=for_prerequisite,
        **more,
    )


def picked(cfg, topics, mode="normal", current=None):
    choice = next_topic(topics, mode, None if current is None else tid(current), cfg)
    return choice.topic_id, choice.reason_code, choice.reason_topic_id


# --- AC-1, AC-2 · a waiting topic, and its return ------------------------------------------------


def test_TM19_a_waiting_topic_is_not_chosen(cfg):
    # AC-1: topic 1 was parked in this session (0 sessions since)
    topics = [topic(1, parked=0), topic(2, stars=2)]

    assert picked(cfg, topics) == (tid(2), "next_in_order", None)


@pytest.mark.parametrize(
    ("offset", "returns"), [(-1, False), (0, True), (1, True)], ids=["N-1", "N", "N+1"]
)
def test_TM19_a_parked_topic_comes_back_after_N_sessions(cfg, offset, returns):
    # AC-2: topic 2 is parked; topic 1 is new and first in order
    topics = [topic(1, stars=2), topic(2, level="weak", parked=back(cfg) + offset)]

    if returns:
        assert picked(cfg, topics) == (tid(2), "park_return", None)
    else:
        assert picked(cfg, topics) == (tid(1), "next_in_order", None)


# --- AC-3, AC-4 · the open topic -----------------------------------------------------------------


def test_TM19_TM01_a_returned_topic_comes_after_the_open_one_and_before_new_ones(cfg):
    # AC-3: topic 3 is open (developing), topic 2 is back, topic 1 is new
    topics = [topic(1), topic(2, level="weak", parked=back(cfg)), topic(3, level="developing")]

    assert picked(cfg, topics, current=3) == (tid(3), "continue_topic", None)
    assert picked(cfg, topics) == (tid(2), "park_return", None)


def test_TM19_a_waiting_open_topic_is_not_continued(cfg):
    # AC-4: the session's topic was parked just now; it is still its current topic
    topics = [topic(1, level="weak", parked=0), topic(2)]

    assert picked(cfg, topics, current=1) == (tid(2), "next_in_order", None)


# --- AC-5 to AC-7 · the prerequisite push -------------------------------------------------------


def test_TM19_SM02_a_park_on_a_prerequisite_error_pushes_the_open_prerequisite(cfg):
    # AC-5: 2 parked for a prerequisite needs 3 (★★ developing); 1 is new and first in order
    deriv = topic(2, level="weak", prereqs=(3,), parked=0, for_prerequisite=True)
    topics = [topic(1), deriv, topic(3, stars=2, level="developing")]

    assert picked(cfg, topics) == (tid(3), "park_prerequisite", tid(2))


def test_TM19_SM02_the_push_follows_open_prerequisites_down(cfg):
    # AC-5: 3 needs 4 (★, not passed) in turn
    deriv = topic(2, level="weak", prereqs=(3,), parked=0, for_prerequisite=True)
    limit = topic(3, stars=2, level="developing", prereqs=(4,))
    topics = [topic(1), deriv, limit, topic(4, stars=1)]

    assert picked(cfg, topics) == (tid(4), "park_prerequisite", tid(2))


@pytest.mark.parametrize("reason", ["fail_streak", "too_many_today"])
def test_TM19_another_park_reason_pushes_nothing(cfg, reason):
    # AC-6: parked_for_prerequisite is false for these reasons (spec §2.2 item 3)
    deriv = topic(2, level="weak", prereqs=(3,), parked=0)
    topics = [topic(1), deriv, topic(3, stars=2, level="developing")]

    assert picked(cfg, topics) == (tid(1), "next_in_order", None)


@pytest.mark.parametrize(
    "prerequisite",
    ["passed", "none", "not on the exam", "waiting"],
)
def test_TM19_no_push_without_an_open_prerequisite(cfg, prerequisite):
    # AC-6: the parked topic waits as usual; the next topic in order is chosen
    prereqs = () if prerequisite == "none" else (3,)
    deriv = topic(2, level="weak", prereqs=prereqs, parked=0, for_prerequisite=True)
    limit = {
        "passed": topic(3, stars=2, level="passed"),
        "none": topic(3, stars=2, level="passed"),
        "not on the exam": topic(3, stars=0),
        "waiting": topic(3, stars=2, level="weak", parked=0),
    }[prerequisite]
    topics = [topic(1), deriv, limit]

    assert picked(cfg, topics) == (tid(1), "next_in_order", None)


def test_TM19_the_push_holds_after_the_topic_is_back(cfg):
    # AC-7: back after N sessions, but its prerequisite is still open
    deriv = topic(2, level="weak", prereqs=(3,), parked=back(cfg), for_prerequisite=True)
    open_limit = topic(3, stars=2, level="developing")

    assert picked(cfg, [topic(1), deriv, open_limit]) == (tid(3), "park_prerequisite", tid(2))

    passed_limit = topic(3, stars=2, level="passed")
    assert picked(cfg, [topic(1), deriv, passed_limit]) == (tid(2), "park_return", None)


# --- AC-8 to AC-10 · final, nothing left, a mode that cuts ---------------------------------------


@pytest.mark.parametrize(("sessions", "chosen"), [(0, 2), ("N", 1)], ids=["waiting", "back"])
def test_TM19_final_reviews_without_waiting_topics_and_without_park_reasons(cfg, sessions, chosen):
    # AC-8: topic 1 has the lowest mastery_eff and is parked for a prerequisite of topic 3
    parked = back(cfg) if sessions == "N" else sessions
    weakest = topic(1, level="weak", mastery=0.1, prereqs=(3,), parked=parked)
    weakest = dataclasses.replace(weakest, parked_for_prerequisite=True)
    topics = [
        weakest,
        topic(2, level="developing", mastery=0.5),
        topic(3, level="weak", mastery=0.6),
    ]

    assert picked(cfg, topics, mode="final") == (tid(chosen), "final_review", None)


def test_TM19_every_topic_waiting_gives_no_topic(cfg):
    # AC-9
    topics = [topic(1, level="weak", parked=0), topic(2, stars=1, level="weak", parked=0)]

    assert picked(cfg, topics) == (None, "all_parked", None)


def test_TM19_a_passed_topic_is_still_practised_when_the_rest_waits(cfg):
    # AC-9
    topics = [topic(1, level="weak", parked=0), topic(2, level="passed", mastery=0.9)]

    assert picked(cfg, topics) == (tid(2), "all_passed", None)


def test_TM19_triage_with_its_only_topic_waiting_takes_normals_queue(cfg):
    # AC-10: triage keeps ★★★ only; that one waits, so a ★ topic is taken
    topics = [topic(1, level="weak", parked=0), topic(2, stars=1)]

    assert picked(cfg, topics, mode="triage") == (tid(2), "next_in_order", None)


# --- AC-11 · a review that is due still comes first ----------------------------------------------


def test_TM17_TM19_a_due_review_comes_before_the_push(cfg):
    # AC-11: plan() puts review_due before every other rule
    due = topic(4, level="passed", mastery=0.9, next_review_at=TODAY - timedelta(days=1))
    deriv = topic(2, level="weak", prereqs=(3,), parked=0, for_prerequisite=True)
    topics = [topic(1), deriv, topic(3, stars=2, level="developing"), due]
    facts = PlanFacts(
        days_left=cfg.planner.triage_days_left + 20,
        daily_minutes=None,
        minutes_per_problem=None,
        current_topic_id=None,
        today=TODAY,
        review_problems_used=0,
    )
    assert cfg.spacing.review_slots_at_session_start > 0

    decision = plan(topics, facts, None, cfg)

    assert (decision.topic_id, decision.reason_code) == (tid(4), "review_due")


# --- AC-24 · a parked topic never comes back as the open topic (self-review) ---------------------


@pytest.mark.parametrize(
    ("for_prerequisite", "expected"),
    [(True, (tid(3), "park_prerequisite", tid(2))), (False, (tid(2), "park_return", None))],
    ids=["prerequisite", "other reason"],
)
def test_TM19_a_returned_topic_is_not_continued(cfg, for_prerequisite, expected):
    # AC-24: the session ended before a decision after the Park, so 2 is still the current topic
    deriv = topic(
        2, level="weak", prereqs=(3,), parked=back(cfg), for_prerequisite=for_prerequisite
    )
    topics = [topic(1), deriv, topic(3, stars=2, level="developing")]

    assert picked(cfg, topics, current=2) == expected
