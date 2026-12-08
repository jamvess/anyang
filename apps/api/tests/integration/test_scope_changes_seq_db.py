"""Rows of one scope edit keep their order on real Supabase (specs/features/scope/scope-edit-chat.md
§2.8 item 2 · migration 0018 · AC-41 · self-review of #188 item 3 · Junior 2026-12-02).

One message writes the user's row and the `system` rows it caused in one statement, so they share
`created_at`. `GET /scope/changes` must still list them in the order the plan wrote them.

Interfaces these tests expect (to be built by /implement-feature):
- `scope_changes.seq` (0018), increasing in the order of `p_changes`
- `SupabaseScopeEditRepository.list_changes` ordered by `(created_at, seq)`
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from supabase import Client

from app.domain.scope_edit import Action
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _prep
from tests.integration.test_room_sessions_db import User
from tests.integration.test_scope_edit_conflict_db import plan
from tests.integration.test_scope_edit_db import _topic, repo

admin = room_db.admin
make_user = room_db.make_user


@pytest.fixture(scope="module")
def user(make_user: Callable[[], User]) -> User:
    return make_user()


@pytest.fixture
def scope(admin: Client, user: User) -> dict[str, Any]:
    """Four topics at importance 1 and no past exam: setting t4 to ★★★ moves the other three to
    ★★ (page terciles with equal pages · compute-importance.md), so one message writes 4 rows."""
    prep = _prep(admin, user)
    topics = [_topic(admin, user.tenant_id, prep, n) for n in range(1, 5)]
    return {"prep": prep, "topics": topics}


def _apply(user: User, prep: str) -> list[tuple[str, str]]:
    edit = plan(user, prep, Action("set_importance", "t4", 3, "อาจารย์เน้น"))
    repo(user).apply(UUID(prep), edit)
    return [(str(c.topic_id), c.actor) for c in edit.changes]


def test_SM08_rows_of_one_message_share_the_time_and_seq_keeps_the_plan_order(
    admin, user, scope
) -> None:
    written = _apply(user, scope["prep"])
    assert written[0][1] == "user" and {a for _, a in written[1:]} == {"system"}

    rows = (
        admin.table("scope_changes")
        .select("topic_id,actor,created_at,seq")
        .eq("exam_prep_id", scope["prep"])
        .order("seq")
        .execute()
        .data
    )
    assert [(r["topic_id"], r["actor"]) for r in rows] == written
    assert len({r["created_at"] for r in rows}) == 1


def test_SM08_the_change_log_lists_the_users_row_before_the_system_rows(admin, user, scope) -> None:
    written = _apply(user, scope["prep"])
    # an update moves the user's row to the end of the table on disk: only seq keeps it first
    first = (
        admin.table("scope_changes")
        .select("id")
        .eq("exam_prep_id", scope["prep"])
        .eq("actor", "user")
        .execute()
        .data[0]["id"]
    )
    admin.table("scope_changes").update({"reason": "อาจารย์เน้นมาก"}).eq("id", first).execute()

    rows = repo(user).list_changes(UUID(scope["prep"]))

    assert [(str(r.topic_id), r.actor) for r in rows] == written
