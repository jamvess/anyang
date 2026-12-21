"""The planner's repository without a database (specs/features/planner/planner-db.md).

Pure helpers of app/db/planner.py: the jsonb of a decision, the start of today in Bangkok, the
count per skill, the topic columns a stage writes, and the error and no-token paths. The rows on
real Supabase are in tests/integration/test_planner_db.py.
"""

import uuid
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest

from app.auth import AuthContext
from app.db.errors import DbUnavailableError
from app.db.planner import (
    PlannerInputs,
    SupabasePlannerRepository,
    count_by_skill,
    decision_json,
    get_planner_repository,
    inputs_json,
    today_start,
    topic_stage_changes,
)
from app.domain.planner import PlanFacts, PlannerDecision, PlanTopic
from app.settings import LearningConfig, get_settings

BKK = timezone(timedelta(hours=7))
T1, T2, S1, S2 = (uuid.uuid4() for _ in range(4))


@pytest.fixture
def cfg() -> LearningConfig:
    return get_settings().learning


def decision(**over: Any) -> PlannerDecision:
    values: dict[str, Any] = {
        "mode": "tight",
        "mode_changed": True,
        "need_minutes": 315.5,
        "available_minutes": 300.0,
        "ratio": 1.0516666,
        "topic_id": T1,
        "reason_code": "next_in_order",
        "reason_topic_id": None,
    }
    values.update(over)
    return PlannerDecision(**values)


def inputs() -> PlannerInputs:
    topic = PlanTopic(
        id=T1,
        name="ลิมิต",
        order_index=1,
        stars=3,
        prereq_ids=(T2,),
        skills_total=4,
        skills_covered=1,
        level="weak",
        mastery_eff=0.42,
    )
    facts = PlanFacts(
        days_left=5, daily_minutes=None, minutes_per_problem=3.5, current_topic_id=None
    )
    return PlannerInputs(topics=(topic,), facts=facts, previous_mode="normal")


# --- AC-1 · the jsonb of a decision --------------------------------------------------------------


def test_TM18_decision_json_has_every_field_as_json() -> None:
    assert decision_json(decision()) == {
        "mode": "tight",
        "mode_changed": True,
        "need_minutes": 315.5,
        "available_minutes": 300.0,
        "ratio": 1.0516666,
        "topic_id": str(T1),
        "reason_code": "next_in_order",
        "reason_topic_id": None,
    }


def test_TM18_decision_json_keeps_a_null_ratio_and_topic() -> None:
    out = decision_json(decision(ratio=None, topic_id=None, reason_code="no_topic"))

    assert out["ratio"] is None and out["topic_id"] is None
    assert out["reason_code"] == "no_topic"


def test_TM18_inputs_json_has_topics_facts_and_previous_mode() -> None:
    out = inputs_json(inputs())

    assert out["previous_mode"] == "normal"
    assert out["facts"] == {
        "days_left": 5,
        "daily_minutes": None,
        "minutes_per_problem": 3.5,
        "current_topic_id": None,
        # review-due.md §2.3 item 5 (Jam ok 2026-12-21 · solo time, Junior to look back)
        "today": None,
        "review_problems_used": 0,
    }
    [topic] = out["topics"]
    assert topic["id"] == str(T1) and topic["prereq_ids"] == [str(T2)]
    assert topic["mastery_eff"] == 0.42 and topic["level"] == "weak"


# --- AC-boundary · the start of today in Bangkok ------------------------------------------------


@pytest.mark.parametrize(
    ("now", "start_utc"),
    [
        (datetime(2026, 12, 1, 10, 0, tzinfo=BKK), datetime(2026, 11, 30, 17, 0, tzinfo=UTC)),
        (datetime(2026, 12, 1, 0, 30, tzinfo=BKK), datetime(2026, 11, 30, 17, 0, tzinfo=UTC)),
        (datetime(2026, 11, 30, 23, 30, tzinfo=BKK), datetime(2026, 11, 29, 17, 0, tzinfo=UTC)),
        # the same instant written in UTC: 16:59:59 UTC is still 30 Nov in Bangkok
        (datetime(2026, 11, 30, 16, 59, 59, tzinfo=UTC), datetime(2026, 11, 29, 17, 0, tzinfo=UTC)),
        (datetime(2026, 11, 30, 17, 0, 0, tzinfo=UTC), datetime(2026, 11, 30, 17, 0, tzinfo=UTC)),
    ],
    ids=["morning", "just-after-midnight", "just-before-midnight", "utc-before", "utc-at"],
)
def test_TM19_today_starts_at_midnight_in_bangkok(now: datetime, start_utc: datetime) -> None:
    assert today_start(now) == start_utc


# --- AC-14 · count per skill --------------------------------------------------------------------


def test_TM19_count_by_skill_counts_rows_and_skips_null_skill() -> None:
    rows = [
        {"skill_id": str(S1)},
        {"skill_id": str(S1)},
        {"skill_id": str(S2)},
        {"skill_id": None},
    ]

    assert count_by_skill(rows) == {S1: 2, S2: 1}


def test_TM19_count_by_skill_of_nothing_is_empty() -> None:
    assert count_by_skill([]) == {}


# --- AC-13, AC-13b · the topic columns a stage writes --------------------------------------------

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=BKK)


def test_TM19_park_writes_its_reason_and_time() -> None:
    assert topic_stage_changes("park", 0, "too_many_today", NOW) == {
        "stage": "park",
        "fail_streak": 0,
        "parked_reason": "too_many_today",
        "parked_at": NOW.isoformat(),
    }


def test_TM19_leaving_park_clears_reason_and_time() -> None:
    assert topic_stage_changes("probe", 0, None, NOW) == {
        "stage": "probe",
        "fail_streak": 0,
        "parked_reason": None,
        "parked_at": None,
    }


def test_TM19_staying_parked_without_a_new_reason_leaves_park_columns() -> None:
    assert topic_stage_changes("park", 2, None, NOW) == {"stage": "park", "fail_streak": 2}


# --- AC-no-token, AC-db-down ---------------------------------------------------------------------


def test_TM18_no_user_no_repository() -> None:
    assert get_planner_repository(None) is None


def test_TM18_a_user_gets_a_repository() -> None:
    auth = AuthContext(tenant_id=uuid.uuid4(), user_id=uuid.uuid4(), token="t")

    assert isinstance(get_planner_repository(auth), SupabasePlannerRepository)


def _broken() -> Any:
    raise ConnectionError("network down")


@pytest.mark.parametrize(
    "call",
    [
        lambda r: r.record_decision(uuid.uuid4(), uuid.uuid4(), decision(), inputs()),
        lambda r: r.previous_mode(uuid.uuid4()),
        lambda r: r.save_session_stage(
            uuid.uuid4(), stage="probe", mode="normal", current_topic_id=None
        ),
        lambda r: r.topic_stage(uuid.uuid4()),
        lambda r: r.save_topic_stage(
            exam_prep_id=uuid.uuid4(),
            topic_id=uuid.uuid4(),
            stage="probe",
            fail_streak=0,
            park_reason=None,
        ),
        lambda r: r.skill_counts(uuid.uuid4(), NOW),
    ],
    ids=[
        "record_decision",
        "previous_mode",
        "save_session_stage",
        "topic_stage",
        "save_topic_stage",
        "skill_counts",
    ],
)
def test_TM18_database_failure_is_db_unavailable(call: Any, cfg: LearningConfig) -> None:
    repo = SupabasePlannerRepository(
        _broken, tenant_id=uuid.uuid4(), user_id=uuid.uuid4(), p_init=cfg.bkt.p_init
    )

    with pytest.raises(DbUnavailableError):
        call(repo)
