"""The planner's repository on real Supabase (specs/features/planner/planner-db.md).

Users from the admin API (deleted afterwards), the repository with each user's JWT so RLS
decides, parent rows seeded with the service role (as the room and ingestion write them).
A and C share a tenant (C's membership is moved to A's tenant before C signs in); B has its own.
Needs migration 0010 on the project.
"""

import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import pytest
from postgrest.exceptions import APIError
from supabase import Client

from app.db.errors import DbUnavailableError
from app.db.planner import PlannerInputs, SupabasePlannerRepository
from app.domain.planner import PlanFacts, PlannerDecision, PlanTopic
from app.settings import get_settings
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User, sign_in

admin = room_db.admin
make_user = room_db.make_user

BKK = timezone(timedelta(hours=7))
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=BKK)
P_INIT = get_settings().learning.bkt.p_init


# --- setup ---------------------------------------------------------------------------------------


def _insert(admin: Client, table: str, row: dict[str, Any]) -> str:
    return admin.table(table).insert(row).execute().data[0]["id"]


def _prep(admin: Client, user: User, tenant: str | None = None) -> str:
    return _insert(
        admin,
        "exam_preps",
        {
            "tenant_id": tenant or user.tenant_id,
            "user_id": user.user_id,
            "title": "planner-db",
            "exam_date": (NOW.date() + timedelta(days=10)).isoformat(),
        },
    )


def _topic(admin: Client, tenant: str, prep: str, order: int = 1) -> str:
    row = {"tenant_id": tenant, "exam_prep_id": prep, "name": f"t{order}", "order_index": order}
    return _insert(admin, "topics", row)


def _skill(admin: Client, tenant: str, topic: str) -> str:
    return _insert(admin, "topic_skills", {"tenant_id": tenant, "topic_id": topic, "name": "s"})


def _session(admin: Client, user: User, prep: str, tenant: str | None = None) -> str:
    row = {"tenant_id": tenant or user.tenant_id, "user_id": user.user_id, "exam_prep_id": prep}
    return _insert(admin, "tutor_sessions", row)


def _problem(
    admin: Client,
    tenant: str,
    session: str,
    topic: str,
    skill: str | None,
    created_at: datetime,
) -> str:
    return _insert(
        admin,
        "problems",
        {
            "tenant_id": tenant,
            "session_id": session,
            "topic_id": topic,
            "skill_id": skill,
            "source": "generated",
            "text": "1+1",
            "reference_answer": "2",
            "answer_format": "numeric",
            "difficulty": 1,
            "purpose": "practice",
            "created_at": created_at.isoformat(),
        },
    )


def _same_tenant_user(admin: Client, make_user: Callable[[], User], tenant: str) -> User:
    """A second user of ``tenant``: the new user's only membership is moved to ``tenant``
    before signing in again.

    This relies on ``custom_access_token_hook`` putting the earliest membership's tenant in the
    JWT (``order by m.created_at limit 1``). If the hook ever lets a user pick a tenant, this
    helper must change to pick ``tenant`` that way instead.
    """
    user = make_user()
    admin.table("memberships").update({"tenant_id": tenant}).eq("user_id", user.user_id).execute()
    return User(user.user_id, tenant, user.email, user.password, sign_in(user.email, user.password))


def repo(user: User) -> SupabasePlannerRepository:
    return SupabasePlannerRepository(
        lambda: user_client(user),
        tenant_id=UUID(user.tenant_id),
        user_id=UUID(user.user_id),
        p_init=P_INIT,
    )


@pytest.fixture(scope="module")
def world(admin: Client, make_user: Callable[[], User]) -> dict[str, Any]:
    a, b = make_user(), make_user()
    c = _same_tenant_user(admin, make_user, a.tenant_id)
    prep, prep2, prep_b = _prep(admin, a), _prep(admin, a), _prep(admin, b)
    t1, t2 = _topic(admin, a.tenant_id, prep, 1), _topic(admin, a.tenant_id, prep, 2)
    t_other_prep = _topic(admin, a.tenant_id, prep2, 1)
    t_b = _topic(admin, b.tenant_id, prep_b, 1)
    return {
        "a": a,
        "b": b,
        "c": c,
        "prep": prep,
        "prep2": prep2,
        "prep_b": prep_b,
        "t1": t1,
        "t2": t2,
        "t_other_prep": t_other_prep,
        "t_b": t_b,
        "s1": _skill(admin, a.tenant_id, t1),
        "s2": _skill(admin, a.tenant_id, t1),
        "s3": _skill(admin, a.tenant_id, t2),
        "session_b": _session(admin, b, prep_b),
        "prep_c": _prep(admin, c, a.tenant_id),
    }


def decision(mode: str = "tight", topic: str | None = None, **over: Any) -> PlannerDecision:
    values: dict[str, Any] = {
        "mode": mode,
        "mode_changed": False,
        "need_minutes": 120.0,
        "available_minutes": 100.0,
        "ratio": 1.2,
        "topic_id": UUID(topic) if topic else None,
        "reason_code": "next_in_order",
        "reason_topic_id": None,
    }
    values.update(over)
    return PlannerDecision(**values)


def inputs(topic: str, previous: str | None = None) -> PlannerInputs:
    plan_topic = PlanTopic(
        id=UUID(topic),
        name="t1",
        order_index=1,
        stars=3,
        prereq_ids=(),
        skills_total=2,
        skills_covered=0,
        level="not_started",
        mastery_eff=0.0,
    )
    facts = PlanFacts(
        days_left=10, daily_minutes=None, minutes_per_problem=None, current_topic_id=None
    )
    return PlannerInputs(topics=(plan_topic,), facts=facts, previous_mode=previous)


def _decisions(admin: Client, **match: str) -> list[dict[str, Any]]:
    query = admin.table("planner_decisions").select("*")
    for column, value in match.items():
        query = query.eq(column, value)
    return query.execute().data


def _decision_row(user: User, session: str, prep: str, mode: str, **over: Any) -> dict[str, Any]:
    return {
        "tenant_id": user.tenant_id,
        "user_id": user.user_id,
        "session_id": session,
        "exam_prep_id": prep,
        "mode": mode,
        "reason_code": "next_in_order",
        "decision": {},
        "inputs": {},
        **over,
    }


# --- §2.3 · record and read decisions ------------------------------------------------------------


def test_TM18_record_decision_saves_one_row_of_the_user(
    admin: Client, world: dict[str, Any]
) -> None:
    """AC-1"""
    a: User = world["a"]
    session = _session(admin, a, world["prep"])

    repo(a).record_decision(
        UUID(session), UUID(world["prep"]), decision("tight", world["t1"]), inputs(world["t1"])
    )

    [row] = _decisions(admin, session_id=session)
    assert (row["tenant_id"], row["user_id"], row["exam_prep_id"]) == (
        a.tenant_id,
        a.user_id,
        world["prep"],
    )
    assert (row["mode"], row["reason_code"]) == ("tight", "next_in_order")
    assert set(row["decision"]) == {
        "mode",
        "mode_changed",
        "need_minutes",
        "available_minutes",
        "ratio",
        "topic_id",
        "reason_code",
        "reason_topic_id",
    }
    assert row["decision"]["topic_id"] == world["t1"]
    assert set(row["inputs"]) == {"topics", "facts", "previous_mode"}


def test_TM18_record_decision_keeps_a_null_ratio(admin: Client, world: dict[str, Any]) -> None:
    """AC-1: ratio null when available = 0"""
    a: User = world["a"]
    session = _session(admin, a, world["prep"])

    repo(a).record_decision(
        UUID(session), UUID(world["prep"]), decision("triage", ratio=None), inputs(world["t1"])
    )

    [row] = _decisions(admin, session_id=session)
    assert row["decision"]["ratio"] is None


def test_TM18_previous_mode_of_a_prep_without_decisions_is_none(
    admin: Client, world: dict[str, Any], make_user: Callable[[], User]
) -> None:
    """AC-2"""
    fresh = make_user()

    assert repo(fresh).previous_mode(UUID(_prep(admin, fresh))) is None


def test_TM18_previous_mode_is_the_latest_row_of_the_prep_across_sessions(
    admin: Client, make_user: Callable[[], User]
) -> None:
    """AC-3"""
    user = make_user()
    prep, other_prep = _prep(admin, user), _prep(admin, user)
    first, second = _session(admin, user, prep), _session(admin, user, prep)
    other = _session(admin, user, other_prep)
    base = datetime(2026, 12, 1, 9, 0, tzinfo=BKK)
    for session, prep_id, mode, minutes in [
        (first, prep, "normal", 0),
        (first, prep, "tight", 1),
        (second, prep, "triage", 2),
        (other, other_prep, "final", 3),
    ]:
        at = (base + timedelta(minutes=minutes)).isoformat()
        admin.table("planner_decisions").insert(
            _decision_row(user, session, prep_id, mode, created_at=at)
        ).execute()

    assert repo(user).previous_mode(UUID(prep)) == "triage"
    assert repo(user).previous_mode(UUID(other_prep)) == "final"


def test_TM18_previous_mode_breaks_a_time_tie_by_the_larger_id(
    admin: Client, make_user: Callable[[], User]
) -> None:
    """AC-4"""
    user = make_user()
    prep = _prep(admin, user)
    session = _session(admin, user, prep)
    at = datetime(2026, 12, 1, 9, 0, tzinfo=BKK).isoformat()
    ids = sorted(str(uuid.uuid4()) for _ in range(2))
    for row_id, mode in zip(ids, ["final", "normal"], strict=True):
        admin.table("planner_decisions").insert(
            _decision_row(user, session, prep, mode, id=row_id, created_at=at)
        ).execute()

    for _ in range(3):
        assert repo(user).previous_mode(UUID(prep)) == "normal"


def test_TM18_session_mode_is_never_read_for_previous_mode(
    admin: Client, make_user: Callable[[], User]
) -> None:
    """AC-9b: tutor_sessions.mode is informational only"""
    user = make_user()
    prep = _prep(admin, user)
    session = _session(admin, user, prep)
    admin.table("planner_decisions").insert(_decision_row(user, session, prep, "tight")).execute()
    admin.table("tutor_sessions").update({"mode": "final"}).eq("id", session).execute()

    assert repo(user).previous_mode(UUID(prep)) == "tight"


# --- §2.2 · RLS and the guard of planner_decisions ----------------------------------------------


@pytest.mark.parametrize("case", ["session of another tenant", "tenant of another user"])
def test_SA06_cannot_insert_a_decision_of_another_tenant(
    admin: Client, world: dict[str, Any], case: str
) -> None:
    """AC-5"""
    a, b = world["a"], world["b"]
    if case == "session of another tenant":
        row = _decision_row(a, world["session_b"], world["prep"], "normal")
    else:
        row = _decision_row(a, world["session_b"], world["prep_b"], "normal", tenant_id=b.tenant_id)

    with pytest.raises(APIError) as refused:
        user_client(a).table("planner_decisions").insert(row).execute()

    assert refused.value.code == "42501", refused.value
    assert _decisions(admin, session_id=world["session_b"]) == []


def test_SA06_same_tenant_user_cannot_write_or_read_anothers_decisions(
    admin: Client, world: dict[str, Any]
) -> None:
    """AC-6"""
    a, c = world["a"], world["c"]
    session = _session(admin, a, world["prep"])
    admin.table("planner_decisions").insert(
        _decision_row(a, session, world["prep"], "normal")
    ).execute()

    with pytest.raises(APIError) as refused:
        user_client(c).table("planner_decisions").insert(
            _decision_row(c, session, world["prep"], "final")
        ).execute()

    assert refused.value.code == "42501", refused.value
    assert user_client(c).table("planner_decisions").select("id").execute().data == []
    assert [r["mode"] for r in _decisions(admin, session_id=session)] == ["normal"]


def test_TM18_cannot_insert_a_decision_under_another_prep_of_the_session(
    admin: Client, world: dict[str, Any]
) -> None:
    """AC-7"""
    a: User = world["a"]
    session = _session(admin, a, world["prep"])

    with pytest.raises(APIError) as refused:
        user_client(a).table("planner_decisions").insert(
            _decision_row(a, session, world["prep2"], "normal")
        ).execute()

    assert refused.value.code == "42501", refused.value
    assert _decisions(admin, session_id=session) == []


def test_SA06_decisions_cannot_be_updated_or_deleted_by_the_owner(
    admin: Client, world: dict[str, Any]
) -> None:
    """AC-8"""
    a: User = world["a"]
    session = _session(admin, a, world["prep"])
    row_id = _insert(admin, "planner_decisions", _decision_row(a, session, world["prep"], "normal"))
    own = user_client(a).table("planner_decisions")

    assert own.update({"mode": "final"}).eq("id", row_id).execute().data == []
    assert user_client(a).table("planner_decisions").delete().eq("id", row_id).execute().data == []
    [row] = _decisions(admin, id=row_id)
    assert row["mode"] == "normal"


# --- §2.4 · stage of the session ----------------------------------------------------------------


def test_TM04_save_session_stage_writes_stage_mode_and_topic(
    admin: Client, world: dict[str, Any]
) -> None:
    """AC-9"""
    a: User = world["a"]
    session = _session(admin, a, world["prep"])

    saved = repo(a).save_session_stage(
        UUID(session), stage="practice", mode="tight", current_topic_id=UUID(world["t1"])
    )

    assert saved is True
    [row] = admin.table("tutor_sessions").select("*").eq("id", session).execute().data
    assert (row["stage"], row["mode"], row["current_topic_id"]) == (
        "practice",
        "tight",
        world["t1"],
    )

    assert repo(a).save_session_stage(
        UUID(session), stage=None, mode="tight", current_topic_id=None
    )
    [row] = admin.table("tutor_sessions").select("*").eq("id", session).execute().data
    assert row["stage"] is None and row["current_topic_id"] is None


@pytest.mark.parametrize("case", ["ended", "another user's", "missing"])
def test_TM04_save_session_stage_of_a_closed_or_foreign_session_is_false(
    admin: Client, world: dict[str, Any], case: str
) -> None:
    """AC-10"""
    a, c = world["a"], world["c"]
    if case == "ended":
        session = _session(admin, a, world["prep"])
        admin.table("tutor_sessions").update(
            {"ended_at": NOW.isoformat(), "end_reason": "user"}
        ).eq("id", session).execute()
    elif case == "another user's":
        session = _session(admin, c, world["prep_c"], a.tenant_id)
    else:
        session = str(uuid.uuid4())

    saved = repo(a).save_session_stage(
        UUID(session), stage="probe", mode="normal", current_topic_id=None
    )

    assert saved is False
    rows = admin.table("tutor_sessions").select("stage").eq("id", session).execute().data
    assert all(r["stage"] is None for r in rows)


@pytest.mark.parametrize("topic", ["t_b", "t_other_prep"])
def test_SA06_session_topic_must_be_a_topic_of_its_prep(
    admin: Client, world: dict[str, Any], topic: str
) -> None:
    """AC-11"""
    a: User = world["a"]
    session = _session(admin, a, world["prep"])

    with pytest.raises(DbUnavailableError):
        repo(a).save_session_stage(
            UUID(session), stage="probe", mode="normal", current_topic_id=UUID(world[topic])
        )

    [row] = admin.table("tutor_sessions").select("*").eq("id", session).execute().data
    assert row["current_topic_id"] is None and row["stage"] is None


# --- §2.5 · stage of the topic ------------------------------------------------------------------


def _progress(admin: Client, user: User, topic: str) -> list[dict[str, Any]]:
    return (
        admin.table("topic_progress")
        .select("*")
        .eq("user_id", user.user_id)
        .eq("topic_id", topic)
        .execute()
        .data
    )


def test_TM04_topic_stage_of_a_new_topic_then_saved(
    admin: Client, world: dict[str, Any], make_user: Callable[[], User]
) -> None:
    """AC-12"""
    user = make_user()
    prep = _prep(admin, user)
    topic = _topic(admin, user.tenant_id, prep)

    assert repo(user).topic_stage(UUID(topic)) is None

    repo(user).save_topic_stage(
        exam_prep_id=UUID(prep),
        topic_id=UUID(topic),
        stage="probe",
        fail_streak=0,
        park_reason=None,
    )

    facts = repo(user).topic_stage(UUID(topic))
    assert facts is not None
    assert (facts.stage, facts.fail_streak, facts.parked_reason, facts.parked_at) == (
        "probe",
        0,
        None,
        None,
    )
    [row] = _progress(admin, user, topic)
    assert float(row["mastery"]) == pytest.approx(P_INIT)
    assert row["level"] == "not_started"


def _seed_progress(
    admin: Client, user: User, prep: str, topic: str, skill: str, **over: Any
) -> None:
    admin.table("topic_progress").insert(
        {
            "tenant_id": user.tenant_id,
            "user_id": user.user_id,
            "exam_prep_id": prep,
            "topic_id": topic,
            "mastery": 0.6,
            "level": "weak",
            "skill_coverage": {skill: 2},
            **over,
        }
    ).execute()


def test_TM19_park_keeps_mastery_level_and_coverage(
    admin: Client, make_user: Callable[[], User]
) -> None:
    """AC-13"""
    user = make_user()
    prep = _prep(admin, user)
    topic = _topic(admin, user.tenant_id, prep)
    skill = _skill(admin, user.tenant_id, topic)
    _seed_progress(admin, user, prep, topic, skill)

    repo(user).save_topic_stage(
        exam_prep_id=UUID(prep),
        topic_id=UUID(topic),
        stage="park",
        fail_streak=0,
        park_reason="too_many_today",
    )

    [row] = _progress(admin, user, topic)
    assert (row["stage"], row["parked_reason"]) == ("park", "too_many_today")
    assert row["parked_at"] is not None
    assert (float(row["mastery"]), row["level"], row["skill_coverage"]) == (
        0.6,
        "weak",
        {skill: 2},
    )
    facts = repo(user).topic_stage(UUID(topic))
    assert facts is not None and facts.skill_coverage == {UUID(skill): 2}


def test_TM19_leaving_park_clears_it_and_staying_keeps_it(
    admin: Client, make_user: Callable[[], User]
) -> None:
    """AC-13b"""
    user = make_user()
    prep = _prep(admin, user)
    topic = _topic(admin, user.tenant_id, prep)
    skill = _skill(admin, user.tenant_id, topic)
    parked_at = datetime(2026, 11, 30, 9, 0, tzinfo=BKK).isoformat()
    _seed_progress(
        admin,
        user,
        prep,
        topic,
        skill,
        stage="park",
        parked_reason="fail_streak",
        parked_at=parked_at,
    )
    r = repo(user)

    r.save_topic_stage(
        exam_prep_id=UUID(prep), topic_id=UUID(topic), stage="park", fail_streak=0, park_reason=None
    )
    [row] = _progress(admin, user, topic)
    assert row["parked_reason"] == "fail_streak"
    assert datetime.fromisoformat(row["parked_at"]) == datetime.fromisoformat(parked_at)

    r.save_topic_stage(
        exam_prep_id=UUID(prep),
        topic_id=UUID(topic),
        stage="probe",
        fail_streak=0,
        park_reason=None,
    )
    [row] = _progress(admin, user, topic)
    assert (row["stage"], row["parked_reason"], row["parked_at"]) == ("probe", None, None)


# --- §2.6 · problems today per skill ------------------------------------------------------------


def test_TM19_skill_counts_counts_problems_served_today_in_own_sessions(
    admin: Client, world: dict[str, Any]
) -> None:
    """AC-14: answered twice, skipped, null skill, another topic, yesterday"""
    a: User = world["a"]
    tenant, t1, t2 = a.tenant_id, world["t1"], world["t2"]
    s1, s2, s3 = world["s1"], world["s2"], world["s3"]
    session = _session(admin, a, world["prep"])
    morning = NOW.replace(hour=8)
    x = _problem(admin, tenant, session, t1, s1, morning)
    for verdict in ("incorrect", "correct"):  # X answered twice (hint ladder)
        admin.table("attempts").insert(
            {
                "tenant_id": tenant,
                "user_id": a.user_id,
                "problem_id": x,
                "topic_id": t1,
                "skill_id": s1,
                "verdict": verdict,
                "is_correct": verdict == "correct",
                "decided_by": "sympy",
            }
        ).execute()
    _problem(admin, tenant, session, t1, s1, morning)  # Y: skipped, no attempt
    _problem(admin, tenant, session, t1, s2, morning)  # Z
    _problem(admin, tenant, session, t1, None, morning)  # W: no skill
    _problem(admin, tenant, session, t2, s3, morning)  # V: another topic
    _problem(admin, tenant, session, t1, s1, NOW - timedelta(days=1))  # U: yesterday

    counts = repo(a).skill_counts(UUID(t1), NOW)

    assert counts == {UUID(s1): 2, UUID(s2): 1}


def test_TM19_a_reopened_problem_counts_once(admin: Client, make_user: Callable[[], User]) -> None:
    """AC-14b: the room shows an open problem of an earlier session again without a new row"""
    user = make_user()
    prep = _prep(admin, user)
    topic = _topic(admin, user.tenant_id, prep)
    skill = _skill(admin, user.tenant_id, topic)
    first = _session(admin, user, prep)
    _problem(admin, user.tenant_id, first, topic, skill, NOW.replace(hour=8))
    _session(admin, user, prep)  # reopened room: no new problems row

    assert repo(user).skill_counts(UUID(topic), NOW) == {UUID(skill): 1}


@pytest.mark.parametrize(
    ("created_at", "counted"),
    [
        (datetime(2026, 11, 30, 23, 59, 59, 999000, tzinfo=BKK), False),
        (datetime(2026, 12, 1, 0, 0, 0, tzinfo=BKK), True),
        (datetime(2026, 12, 1, 0, 0, 0, 1000, tzinfo=BKK), True),
    ],
    ids=["before-midnight", "at-midnight", "after-midnight"],
)
def test_TM19_skill_counts_day_starts_at_midnight_in_bangkok(
    admin: Client, make_user: Callable[[], User], created_at: datetime, counted: bool
) -> None:
    """AC-boundary"""
    user = make_user()
    prep = _prep(admin, user)
    topic = _topic(admin, user.tenant_id, prep)
    skill = _skill(admin, user.tenant_id, topic)
    session = _session(admin, user, prep)
    _problem(admin, user.tenant_id, session, topic, skill, created_at)

    counts = repo(user).skill_counts(UUID(topic), NOW)

    assert counts == ({UUID(skill): 1} if counted else {})


def test_SA06_skill_counts_ignores_other_users_problems(
    admin: Client, world: dict[str, Any], make_user: Callable[[], User]
) -> None:
    """AC-15: C shares A's tenant (problems RLS shows C's rows to A), B is another tenant"""
    a, b, c = world["a"], world["b"], world["c"]
    user = make_user()  # a clean owner, so A's other tests do not change the count
    prep = _prep(admin, user)
    topic = _topic(admin, user.tenant_id, prep)
    skill = _skill(admin, user.tenant_id, topic)
    morning = NOW.replace(hour=8)
    own = _session(admin, user, prep)
    _problem(admin, user.tenant_id, own, topic, skill, morning)
    # C shares A's tenant: C's problem today on a topic of A's prep that A never studied
    topic_a = _topic(admin, a.tenant_id, world["prep"], 9)
    skill_a = _skill(admin, a.tenant_id, topic_a)
    session_c = _session(admin, c, world["prep_c"], a.tenant_id)
    _problem(admin, a.tenant_id, session_c, topic_a, skill_a, morning)
    # B: another tenant, on B's topic
    _problem(admin, b.tenant_id, world["session_b"], world["t_b"], None, morning)

    assert repo(user).skill_counts(UUID(topic), NOW) == {UUID(skill): 1}
    assert repo(a).skill_counts(UUID(topic_a), NOW) == {}
    assert repo(a).skill_counts(UUID(world["t_b"]), NOW) == {}
