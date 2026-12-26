"""The buddy's repository on real Supabase (specs/features/tutor/buddy-room.md §3, §5 · AC-18,
AC-tenant · TM-05, SA-06).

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
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _insert, _prep, _same_tenant_user, _session, _topic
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
