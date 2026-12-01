"""Scope edit by chat on real Supabase (specs/features/scope/scope-edit-chat.md §2.4, §2.5, §2.8 ·
migration 0013 · AC-22, AC-26, AC-27, AC-29, AC-tenant, AC-tenant-apply, AC-owner · SA-06).

Every write goes through the user's JWT, so RLS and the guards decide. User b is of another
tenant; user c shares a's tenant (as in test_planner_db.py) but not a's prep.

Interfaces these tests expect (to be built by /implement-feature):
- `app/db/scope_edit.py` `SupabaseScopeEditRepository(connect, auth)` with the methods of
  test_scope_chat_api.py / test_scope_changes_api.py
- `public.apply_scope_edit(p_exam_prep_id uuid, p_topics jsonb, p_skills jsonb, p_changes jsonb)`
  · `security invoker` · `p_topics`: the full state of every changed or new topic
  (`id, name, order_index, importance, importance_reason, importance_source, signal_r, status,
  origin, prereq_ids`) · `p_skills`: `[{id, excluded}]` · `p_changes`: `[{topic_id, op, before,
  after, reason, actor}]` · tenant and prep of new rows come from the caller and the argument
- `public.scope_messages` (owner-only RLS, guard on `exam_prep_id`)
"""

import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest
from postgrest.exceptions import APIError
from supabase import Client

from app.auth import AuthContext
from app.db.scope import SupabaseScopeRepository
from app.db.scope_edit import SupabaseScopeEditRepository
from app.domain.scope_edit import Change, EditPlan, EditSkill, EditTopic
from app.services import scope_db
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _insert, _prep, _same_tenant_user, _skill
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User

admin = room_db.admin
make_user = room_db.make_user


def _topic(admin: Client, tenant: str, prep: str, order: int, importance: int = 1) -> str:
    row = {
        "tenant_id": tenant,
        "exam_prep_id": prep,
        "name": f"t{order}",
        "order_index": order,
        "importance": importance,
        "importance_reason": "ไม่เคยออก",
    }
    return _insert(admin, "topics", row)


@pytest.fixture(scope="module")
def world(admin: Client, make_user: Callable[[], User]) -> dict[str, Any]:
    a, b = make_user(), make_user()
    c = _same_tenant_user(admin, make_user, a.tenant_id)
    prep, prep_b = _prep(admin, a), _prep(admin, b)
    t1, t2 = _topic(admin, a.tenant_id, prep, 1), _topic(admin, a.tenant_id, prep, 2)
    return {
        "a": a,
        "b": b,
        "c": c,
        "prep": prep,
        "prep_b": prep_b,
        "t1": t1,
        "t2": t2,
        "skill": _skill(admin, a.tenant_id, t2),
        "t_b": _topic(admin, b.tenant_id, prep_b, 1),
    }


def repo(user: User) -> SupabaseScopeEditRepository:
    auth = AuthContext(tenant_id=UUID(user.tenant_id), user_id=UUID(user.user_id), token=user.token)
    return SupabaseScopeEditRepository(lambda: user_client(user), auth)


def topic_row(admin: Client, topic: str) -> dict[str, Any]:
    return admin.table("topics").select("*").eq("id", topic).single().execute().data


def rename_plan(topic: str, old: str, new: str) -> EditPlan:
    t = EditTopic(UUID(topic), new, 1, 1, "computed", "ไม่เคยออก", "draft", "doc")
    change = Change(UUID(topic), "rename", {"name": old}, {"name": new}, None, "user")
    return EditPlan(topics=(t,), skills=(), changes=(change,), recompute=False)


def rpc_args(prep: str, topic: str, name: str, op: str = "rename") -> dict[str, Any]:
    return {
        "p_exam_prep_id": prep,
        "p_topics": [
            {
                "id": topic,
                "name": name,
                "order_index": 1,
                "importance": 1,
                "importance_reason": "x",
                "importance_source": "computed",
                "signal_r": 0,
                "status": "draft",
                "origin": "doc",
                "prereq_ids": [],
            }
        ],
        "p_skills": [],
        "p_changes": [
            {
                "topic_id": topic,
                "op": op,
                "before": None,
                "after": None,
                "reason": None,
                "actor": "user",
            }
        ],
    }


# --- apply_scope_edit: all at once (AC-22) ------------------------------------------------------


def test_SM07_apply_writes_topics_skills_and_changes_together(admin, world) -> None:
    a: User = world["a"]
    plan = rename_plan(world["t1"], "t1", "ลิมิต")
    skill = EditSkill(UUID(world["skill"]), UUID(world["t2"]), "s", 0, True)
    plan = EditPlan(
        topics=plan.topics,
        skills=(skill,),
        changes=(
            *plan.changes,
            Change(
                UUID(world["t2"]),
                "exclude_skill",
                {"skill_name": "s"},
                {"skill_name": "s"},
                None,
                "user",
            ),
        ),
        recompute=False,
    )

    repo(a).apply(UUID(world["prep"]), plan)

    assert topic_row(admin, world["t1"])["name"] == "ลิมิต"
    [s] = admin.table("topic_skills").select("excluded").eq("id", world["skill"]).execute().data
    assert s["excluded"] is True
    ops = {
        r["op"]
        for r in admin.table("scope_changes")
        .select("op")
        .eq("exam_prep_id", world["prep"])
        .execute()
        .data
    }
    assert {"rename", "exclude_skill"} <= ops


def test_SM07_a_failing_row_rolls_back_the_whole_edit(admin, world) -> None:
    # AC-22: a change row outside the op check fails after the topic update → nothing stays
    a: User = world["a"]
    before = topic_row(admin, world["t2"])["name"]
    with pytest.raises(APIError):
        user_client(a).rpc(
            "apply_scope_edit", rpc_args(world["prep"], world["t2"], "ใหม่", op="delete")
        ).execute()
    assert topic_row(admin, world["t2"])["name"] == before


# --- who may apply (AC-tenant-apply · Junior §10 item 3) ------------------------------------------


@pytest.mark.parametrize("who", ["b", "c"])
def test_SA06_another_user_cannot_apply_edits_to_my_prep(admin, world, who) -> None:
    # b: another tenant · c: same tenant, not the prep's owner (topics are tenant_rows)
    other: User = world[who]
    before = topic_row(admin, world["t1"])
    count = len(
        admin.table("scope_changes").select("id").eq("exam_prep_id", world["prep"]).execute().data
    )

    with pytest.raises(APIError):
        user_client(other).rpc(
            "apply_scope_edit", rpc_args(world["prep"], world["t1"], "โดนแก้")
        ).execute()

    assert topic_row(admin, world["t1"]) == before
    after = (
        admin.table("scope_changes").select("id").eq("exam_prep_id", world["prep"]).execute().data
    )
    assert len(after) == count


def test_SA06_a_topic_of_another_prep_cannot_ride_along(admin, world) -> None:
    # a's own prep, b's topic: refused, b's topic unchanged
    a: User = world["a"]
    before = topic_row(admin, world["t_b"])
    with pytest.raises(APIError):
        user_client(a).rpc("apply_scope_edit", rpc_args(world["prep"], world["t_b"], "x")).execute()
    assert topic_row(admin, world["t_b"]) == before


# --- reading (AC-tenant, AC-26, AC-27, AC-29) -----------------------------------------------------


@pytest.mark.parametrize("who", ["b", "c"])
def test_SA06_another_user_does_not_see_my_prep(world, who) -> None:
    assert repo(world[who]).edit_facts(UUID(world["prep"])) is None


def test_SM08_change_log_follows_the_last_confirm(admin, world) -> None:
    # AC-26, AC-27, AC-29
    a: User = world["a"]
    prep = UUID(world["prep"])
    edits = repo(a)
    scope = SupabaseScopeRepository(lambda: user_client(a))

    edits.apply(prep, rename_plan(world["t1"], "ลิมิต", "ลิมิต 2"))
    assert [r.op for r in edits.list_changes(prep)][-1] == "rename"  # never confirmed: all rows

    scope_db.confirm(scope, prep, UUID(a.tenant_id), datetime.now(UTC))
    assert edits.list_changes(prep) == []  # AC-29
    edits.apply(prep, rename_plan(world["t1"], "ลิมิต 2", "ลิมิต 3"))

    rows = edits.list_changes(prep)
    assert [(r.op, r.after, r.topic_name) for r in rows] == [("rename", {"name": "ลิมิต 3"}, "ลิมิต 3")]
    assert scope_db.scope_of(scope, prep, date.today()).status == "draft"  # AC-26


# --- scope_messages (AC-owner, AC-tenant) -------------------------------------------------------


def test_SM06_messages_are_kept_and_read_back_in_order(world) -> None:
    a: User = world["a"]
    prep = UUID(world["prep"])
    repo(a).add_messages(prep, [("user", "ตัดกราฟออก"), ("tutor", "ตัดแล้ว")])
    assert repo(a).recent_messages(prep, 1)[-2:] == [("user", "ตัดกราฟออก"), ("tutor", "ตัดแล้ว")]


def test_SA06_messages_are_the_owners_only(world) -> None:
    # AC-owner: c is in a's tenant but does not see a's messages
    a: User = world["a"]
    repo(a).add_messages(UUID(world["prep"]), [("user", "ของ a")])
    for who in ("b", "c"):
        rows = (
            user_client(world[who])
            .table("scope_messages")
            .select("id")
            .eq("exam_prep_id", world["prep"])
            .execute()
            .data
        )
        assert rows == []


@pytest.mark.parametrize("who", ["b", "c"])
def test_SA06_a_message_cannot_point_at_someone_elses_prep(admin, world, who) -> None:
    # guard of 0013 (#148: a foreign key ignores RLS)
    other: User = world[who]
    row = {
        "id": str(uuid.uuid4()),
        "tenant_id": other.tenant_id,
        "user_id": other.user_id,
        "exam_prep_id": world["prep"],
        "role": "user",
        "content": "แทรก",
    }
    with pytest.raises(APIError) as refused:
        user_client(other).table("scope_messages").insert(row).execute()
    assert refused.value.code == "42501", refused.value
    assert admin.table("scope_messages").select("id").eq("id", row["id"]).execute().data == []


def test_SA06_messages_cannot_be_changed_or_deleted(admin, world) -> None:
    a: User = world["a"]
    repo(a).add_messages(UUID(world["prep"]), [("user", "เดิม")])
    mine = user_client(a)
    mine.table("scope_messages").update({"content": "แก้"}).eq(
        "exam_prep_id", world["prep"]
    ).execute()
    mine.table("scope_messages").delete().eq("exam_prep_id", world["prep"]).execute()
    rows = (
        admin.table("scope_messages")
        .select("content")
        .eq("exam_prep_id", world["prep"])
        .execute()
        .data
    )
    assert "เดิม" in [r["content"] for r in rows] and "แก้" not in [r["content"] for r in rows]
