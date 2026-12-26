"""The buddy's repository on real Supabase (specs/features/tutor/buddy-room.md §2.2, §2.3, §3, §5 ·
AC-18, AC-tenant · TM-05, SA-06).

Users from the admin API (deleted afterwards), the repository with each user's JWT so RLS
decides, parent rows seeded with the service role. A and C share a tenant; B has its own.
Needs migration 0019 (`buddy_events` owner_insert / owner_select) on the project.
"""

import uuid
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from supabase import Client

from app.db.buddy import BuddyEventFacts, SupabaseBuddyRepository
from app.db.errors import DbUnavailableError
from app.domain.buddy import Mistake
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import (
    NOW,
    _insert,
    _prep,
    _problem,
    _same_tenant_user,
    _session,
    _skill,
    _topic,
)
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User

admin = room_db.admin
make_user = room_db.make_user

TRAP = "x² + 49 แยกไม่ได้ในจำนวนจริง"


def repo(user: User) -> SupabaseBuddyRepository:
    return SupabaseBuddyRepository(
        lambda: user_client(user), tenant_id=UUID(user.tenant_id), user_id=UUID(user.user_id)
    )


def _message(admin: Client, tenant: str, session: str) -> str:
    row = {"tenant_id": tenant, "session_id": session, "role": "buddy", "content": "เดี๋ยวนะพี่"}
    return _insert(admin, "messages", row)


def event(session: str, topic: str, role: str = "ask_trap", **more: Any) -> dict[str, Any]:
    return {
        "session_id": UUID(session),
        "topic_id": UUID(topic),
        "role": role,
        "trigger": "teach_ended",
        "seed": {"text": TRAP},
        "message_id": None,
        **more,
    }


@pytest.fixture(scope="module")
def world(admin: Client, make_user: Callable[[], User]) -> dict[str, Any]:
    a, b = make_user(), make_user()
    c = _same_tenant_user(admin, make_user, a.tenant_id)
    prep, prep_b = _prep(admin, a), _prep(admin, b)
    topic = _topic(admin, a.tenant_id, prep, 1)
    return {
        "a": a,
        "b": b,
        "c": c,
        "prep": prep,
        "topic": topic,
        "topic_b": _topic(admin, b.tenant_id, prep_b, 1),
        "session_b": _session(admin, b, prep_b),
    }


def test_TM05_the_owner_writes_and_reads_back_buddy_events(
    admin: Client, world: dict[str, Any]
) -> None:
    # AC-18
    a = world["a"]
    session, earlier = _session(admin, a, world["prep"]), _session(admin, a, world["prep"])
    message = _message(admin, a.tenant_id, session)

    repo(a).add_event(**event(session, world["topic"], message_id=UUID(message)))
    repo(a).add_event(**event(earlier, world["topic"], "wrong_demo", seed={"text": "คูณผิด"}))
    repo(a).add_event(**event(session, world["topic"], "encourage", seed=None))

    stored = admin.table("buddy_events").select("*").eq("session_id", session).execute().data
    assert {(r["tenant_id"], r["role"], r["message_id"]) for r in stored} == {
        (a.tenant_id, "ask_trap", message),
        (a.tenant_id, "encourage", None),
    }
    assert sorted(repo(a).session_events(UUID(session)), key=lambda e: e.role) == [
        BuddyEventFacts(UUID(world["topic"]), "ask_trap", TRAP),
        BuddyEventFacts(UUID(world["topic"]), "encourage", None),
    ]
    assert {TRAP, "คูณผิด"} <= set(repo(a).used_seeds())


def test_TM05_buddy_muted_reads_the_session(admin: Client, world: dict[str, Any]) -> None:
    # spec §2.2 (`buddy_muted` · AC-4 reads it through this repository)
    a = world["a"]
    session = _session(admin, a, world["prep"])
    assert repo(a).buddy_muted(UUID(session)) is False

    admin.table("tutor_sessions").update({"buddy_muted": True}).eq("id", session).execute()

    assert repo(a).buddy_muted(UUID(session)) is True


@pytest.mark.parametrize("who", ["b", "c"], ids=["other tenant", "same tenant"])
def test_SA06_another_user_cannot_write_or_read_the_owners_buddy_events(
    admin: Client, world: dict[str, Any], who: str
) -> None:
    # AC-tenant
    a, other = world["a"], world[who]
    session = _session(admin, a, world["prep"])
    seed = f"trap-{uuid.uuid4()}"
    repo(a).add_event(**event(session, world["topic"], seed={"text": seed}))

    with pytest.raises(DbUnavailableError):
        repo(other).add_event(**event(session, world["topic"]))

    assert repo(other).session_events(UUID(session)) == []
    assert seed not in repo(other).used_seeds()
    rows = admin.table("buddy_events").select("id").eq("session_id", session).execute().data
    assert len(rows) == 1


def test_SA06_a_user_cannot_write_a_buddy_event_into_another_tenant(
    world: dict[str, Any],
) -> None:
    # AC-tenant: the row's tenant is the repository's; B's session under A's tenant is refused
    with pytest.raises(DbUnavailableError):
        repo(world["a"]).add_event(**event(world["session_b"], world["topic_b"]))


# --- reads of the skill and the topic (§2.2, §2.3 · Jam's test review, 2026-12-26) ----------------


def _material(admin: Client, user: User, prep: str) -> str:
    name = f"exam-{uuid.uuid4()}.pdf"
    row = {
        "tenant_id": user.tenant_id,
        "exam_prep_id": prep,
        "storage_path": f"{user.tenant_id}/{prep}/{name}",
        "file_name": name,
        "kind": "past_exam",
        "kind_confirmed": True,
        "status": "confirmed",
    }
    return _insert(admin, "materials", row)


def _question(
    admin: Client, user: User, material: str, skill: str, q_no: str, page_no: int | None, trap
) -> None:
    row = {
        "tenant_id": user.tenant_id,
        "material_id": material,
        "q_no": q_no,
        "page_no": page_no,
        "text": f"ข้อ {q_no}",
        "skill_id": skill,
        "trap": trap,
    }
    _insert(admin, "past_exam_questions", row)


def _attempt(
    admin: Client, user: User, problem: str, topic: str, skill: str | None, correct: bool, error
) -> None:
    row = {
        "tenant_id": user.tenant_id,
        "user_id": user.user_id,
        "problem_id": problem,
        "topic_id": topic,
        "skill_id": skill,
        "verdict": "correct" if correct else "incorrect",
        "is_correct": correct,
        "error_type": error,
        "decided_by": "sympy",
    }
    _insert(admin, "attempts", row)


def test_TM05_traps_come_in_exam_order_without_empty_ones(
    admin: Client, world: dict[str, Any]
) -> None:
    # §2.2: page_no, q_no (null pages last), then id · empty and null traps left out
    a = world["a"]
    skill, other = (
        _skill(admin, a.tenant_id, world["topic"]),
        _skill(admin, a.tenant_id, world["topic"]),
    )
    material = _material(admin, a, world["prep"])
    _question(admin, a, material, skill, "1", 2, "ข")
    _question(admin, a, material, skill, "1", None, "ค")
    _question(admin, a, material, skill, "2", 1, "ก")
    _question(admin, a, material, skill, "3", 1, "   ")
    _question(admin, a, material, skill, "4", 1, None)
    _question(admin, a, material, other, "1", 1, "ของ skill อื่น")

    assert repo(a).traps(UUID(skill)) == ["ก", "ข", "ค"]


def test_TM05_mistakes_skip_values_that_do_not_parse(admin: Client, world: dict[str, Any]) -> None:
    # §2.2: `common_mistakes` as CommonMistake · a value that does not parse is skipped
    a = world["a"]
    skill = _skill(admin, a.tenant_id, world["topic"])
    mistakes = [
        {"error_type": "calculation", "text": "คูณผิด"},
        {"error_type": "not-a-type", "text": "x"},
        "just text",
    ]
    admin.table("topic_skills").update({"common_mistakes": mistakes}).eq("id", skill).execute()

    assert repo(a).mistakes(UUID(skill)) == [Mistake("calculation", "คูณผิด")]


def test_TM05_wrong_counts_and_error_types_are_the_users_own(
    admin: Client, world: dict[str, Any]
) -> None:
    # §2.2 `user_error_types` · §2.3 wrong attempts per skill of the topic; another user's
    # attempts (same tenant), a null skill and right answers do not count
    a, c, tenant, topic = world["a"], world["c"], world["a"].tenant_id, world["topic"]
    s1, s2 = _skill(admin, tenant, topic), _skill(admin, tenant, topic)
    session = _session(admin, a, world["prep"])
    problem = _problem(admin, tenant, session, topic, s1, NOW)
    _attempt(admin, a, problem, topic, s1, False, "sign")
    _attempt(admin, a, problem, topic, s1, False, "calculation")
    _attempt(admin, a, problem, topic, s1, True, None)
    _attempt(admin, a, problem, topic, s2, False, None)
    _attempt(admin, a, problem, topic, None, False, "concept")
    _attempt(admin, c, problem, topic, s2, False, "wrong_method")

    assert repo(a).wrong_counts(UUID(topic)) == {UUID(s1): 2, UUID(s2): 1}
    assert repo(a).user_error_types(UUID(s1)) == {"sign", "calculation"}
    assert repo(a).user_error_types(UUID(s2)) == frozenset()
