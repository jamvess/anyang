"""`messages.intent` on real Supabase (specs/features/tutor/intent-router.md §2.5, §5 · AC-18,
AC-tenant · SA-09, SA-06).

Users from the admin API (deleted afterwards), the room repository with each user's JWT so RLS
decides, parent rows seeded with the service role. A and B are in different tenants. No
migration: `messages.intent` is in 0001_init.sql.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from supabase import Client

from app.db.room import SupabaseRoomRepository
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _prep, _session
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User

admin = room_db.admin
make_user = room_db.make_user


def repo(user: User) -> SupabaseRoomRepository:
    return SupabaseRoomRepository(lambda: user_client(user))


@pytest.fixture(scope="module")
def world(admin: Client, make_user: Callable[[], User]) -> dict[str, Any]:
    a, b = make_user(), make_user()
    return {"a": a, "b": b, "session": UUID(_session(admin, a, _prep(admin, a)))}


def test_SA09_the_owner_saves_and_reads_back_the_intent(world: dict[str, Any]) -> None:
    # AC-18
    a: User = world["a"]
    session: UUID = world["session"]

    saved = repo(a).add_message(
        tenant_id=UUID(a.tenant_id),
        session_id=session,
        role="user",
        content="ไม่ไหวแล้ว",
        input_mode="text",
        intent="distress",
    )
    plain = repo(a).add_message(
        tenant_id=UUID(a.tenant_id),
        session_id=session,
        role="tutor",
        content="พักก่อนได้นะ",
        input_mode=None,
    )

    assert saved.intent == "distress"
    by_id = {m.id: m for m in repo(a).list_messages(session)}
    assert by_id[saved.id].intent == "distress"
    assert by_id[plain.id].intent is None


def test_SA06_another_tenant_does_not_see_the_message_or_its_intent(
    world: dict[str, Any],
) -> None:
    # AC-tenant
    a: User = world["a"]
    session: UUID = world["session"]
    repo(a).add_message(
        tenant_id=UUID(a.tenant_id),
        session_id=session,
        role="user",
        content="ไม่ไหวแล้ว",
        input_mode="text",
        intent="distress",
    )

    assert repo(world["b"]).list_messages(session) == []


def test_SA09_SA06_the_owner_sets_the_intent_later_and_another_tenant_cannot(
    world: dict[str, Any],
) -> None:
    # spec §2.5 · self-review #209: saved first, the router's intent set after
    a: User = world["a"]
    session: UUID = world["session"]
    message = repo(a).add_message(
        tenant_id=UUID(a.tenant_id),
        session_id=session,
        role="user",
        content="ไม่รู้จะอยู่ไปทำไมแล้ว",
        input_mode="text",
    )

    repo(world["b"]).set_intent(message.id, "emotion")  # RLS: no row of B's tenant matches
    unchanged = {m.id: m for m in repo(a).list_messages(session)}[message.id]
    repo(a).set_intent(message.id, "distress")
    tagged = {m.id: m for m in repo(a).list_messages(session)}[message.id]

    assert unchanged.intent is None
    assert tagged.intent == "distress"
