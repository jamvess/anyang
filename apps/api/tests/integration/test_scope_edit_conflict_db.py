"""Scope edit that lost a race, and the clock of scope_messages, on real Supabase
(specs/features/scope/scope-edit-chat.md §2.4, §2.5a · migration 0017 · AC-33, AC-34, AC-36 ·
review of #188 (b), (c), (e) · Junior 2026-12-02).

The user reads the scope, then something else changes it while A8 thinks: another message of
the same user (simulated with the service role) or ingestion deleting or adding a topic. The
write must refuse with PT409 and change nothing; PT409 must come back at once, not after
PostgREST retries (the lesson of 0016).

Interfaces these tests expect (to be built by /implement-feature), besides those of
test_scope_edit_db.py:
- `app/db/scope_edit.py` `ScopeConflictError`, raised by `SupabaseScopeEditRepository.apply`
  on PT409
- `public.apply_scope_edit(p_exam_prep_id, p_topics, p_skills, p_changes, p_expected)` (0017)
- `scope_messages.seq` and the trigger that sets `created_at` from the database clock
"""

import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from supabase import Client

from app.db.scope_edit import ScopeConflictError
from app.domain.scope_edit import (
    Action,
    EditPlan,
    importance_input,
    keys_of,
    plan_edit,
    with_importance,
)
from app.domain.stars import compute_importance
from app.settings import get_settings
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _insert, _prep, _skill
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User
from tests.integration.test_scope_edit_db import _topic, repo

admin = room_db.admin
make_user = room_db.make_user

SETTINGS = get_settings()
# PT409 comes back in one round trip; 40001 made PostgREST retry until the client timed out
QUICK_SECONDS = 10


@pytest.fixture(scope="module")
def user(make_user: Callable[[], User]) -> User:
    return make_user()


@pytest.fixture
def scope(admin: Client, user: User) -> dict[str, str]:
    """A fresh prep per test: two topics, a skill on the second."""
    prep = _prep(admin, user)
    t1 = _topic(admin, user.tenant_id, prep, 1)
    t2 = _topic(admin, user.tenant_id, prep, 2)
    return {"prep": prep, "t1": t1, "t2": t2, "skill": _skill(admin, user.tenant_id, t2)}


def plan(user: User, prep: str, *actions: Action) -> EditPlan:
    """What the room does: read, plan, compute importance when needed."""
    facts = repo(user).edit_facts(UUID(prep))
    assert facts is not None
    keys = keys_of(facts.topics, facts.skills)
    made = plan_edit(
        facts.topics, facts.skills, keys, list(actions), SETTINGS.ai.guards, uuid.uuid4
    )
    assert isinstance(made, EditPlan), made
    if not made.recompute:
        return made
    results = compute_importance(
        importance_input(made, facts.page_counts),
        facts.exams,
        facts.appearances,
        SETTINGS.learning.stars,
    )
    return with_importance(made, results, facts.topics)


def snapshot(admin: Client, prep: str) -> dict[str, Any]:
    topics = admin.table("topics").select("*").eq("exam_prep_id", prep).order("id").execute().data
    ids = [t["id"] for t in topics]
    skills = admin.table("topic_skills").select("*").in_("topic_id", ids).order("id").execute()
    changes = admin.table("scope_changes").select("id").eq("exam_prep_id", prep).execute()
    return {"topics": topics, "skills": skills.data, "changes": changes.data}


def refused(user: User, prep: str, edit: EditPlan) -> None:
    start = time.monotonic()
    with pytest.raises(ScopeConflictError):
        repo(user).apply(UUID(prep), edit)
    assert time.monotonic() - start < QUICK_SECONDS


# --- (b) another write since the read (AC-33) -----------------------------------------------------


def test_SM07_a_rename_since_the_read_refuses_the_edit(admin, user, scope) -> None:
    edit = plan(user, scope["prep"], Action("rename", "t1", "ลิมิต", None))
    admin.table("topics").update({"name": "ชื่อจากอีกแท็บ"}).eq("id", scope["t2"]).execute()
    before = snapshot(admin, scope["prep"])

    refused(user, scope["prep"], edit)

    assert snapshot(admin, scope["prep"]) == before


def test_SM07_a_skill_changed_since_the_read_refuses_the_edit(admin, user, scope) -> None:
    edit = plan(user, scope["prep"], Action("rename", "t1", "ลิมิต", None))
    admin.table("topic_skills").update({"excluded": True}).eq("id", scope["skill"]).execute()
    before = snapshot(admin, scope["prep"])

    refused(user, scope["prep"], edit)

    assert snapshot(admin, scope["prep"]) == before


def test_SM07_the_second_of_two_messages_from_the_same_read_is_refused(admin, user, scope) -> None:
    # two messages planned from the same read: the first wins, the second sees its write
    first = plan(user, scope["prep"], Action("rename", "t1", "ลิมิต", None))
    second = plan(user, scope["prep"], Action("set_importance", "t2", 3, "เน้น"))

    repo(user).apply(UUID(scope["prep"]), first)
    refused(user, scope["prep"], second)

    rows = {t["id"]: t for t in snapshot(admin, scope["prep"])["topics"]}
    assert rows[scope["t1"]]["name"] == "ลิมิต"
    assert rows[scope["t2"]]["importance_source"] == "computed"


def test_SM07_an_edit_on_the_state_it_read_goes_through(admin, user, scope) -> None:
    edit = plan(user, scope["prep"], Action("rename", "t1", "ลิมิต", None))

    repo(user).apply(UUID(scope["prep"]), edit)

    rows = {t["id"]: t for t in snapshot(admin, scope["prep"])["topics"]}
    assert rows[scope["t1"]]["name"] == "ลิมิต"


# --- (c) ingestion changed the topics since the read (AC-34) --------------------------------------


def test_SM07_a_topic_deleted_since_the_read_is_not_inserted_again(admin, user, scope) -> None:
    edit = plan(user, scope["prep"], Action("set_importance", "t1", 3, "เน้น"))
    admin.table("topics").delete().eq("id", scope["t2"]).execute()

    refused(user, scope["prep"], edit)

    rows = admin.table("topics").select("id").eq("id", scope["t2"]).execute().data
    assert rows == []
    changes = admin.table("scope_changes").select("id").eq("exam_prep_id", scope["prep"]).execute()
    assert changes.data == []


def test_SM07_a_topic_added_since_the_read_refuses_the_edit(admin, user, scope) -> None:
    edit = plan(user, scope["prep"], Action("reorder", "t2", 1, None))
    _topic(admin, user.tenant_id, scope["prep"], 3)
    before = snapshot(admin, scope["prep"])

    refused(user, scope["prep"], edit)

    assert snapshot(admin, scope["prep"]) == before


def test_SM07_add_topic_on_an_unchanged_scope_inserts_it(admin, user, scope) -> None:
    edit = plan(user, scope["prep"], Action("add_topic", None, "อนุพันธ์ย่อย", None))

    repo(user).apply(UUID(scope["prep"]), edit)

    names = [t["name"] for t in snapshot(admin, scope["prep"])["topics"]]
    assert "อนุพันธ์ย่อย" in names


# --- (e) scope_messages time from the database clock (AC-36) --------------------------------------


def test_SM06_message_time_is_the_databases_and_seq_keeps_the_order(admin, user, scope) -> None:
    prep = scope["prep"]
    old = datetime(2000, 1, 1, tzinfo=UTC).isoformat()
    rows = [
        {
            "tenant_id": user.tenant_id,
            "user_id": user.user_id,
            "exam_prep_id": prep,
            "role": role,
            "content": content,
            "created_at": old,
        }
        for role, content in [("user", "ตัดกราฟออก"), ("tutor", "ตัดแล้ว")]
    ]
    user_client(user).table("scope_messages").insert(rows).execute()

    saved = (
        user_client(user)
        .table("scope_messages")
        .select("role,created_at,seq")
        .eq("exam_prep_id", prep)
        .order("created_at")
        .order("seq")
        .execute()
        .data
    )
    assert [r["role"] for r in saved] == ["user", "tutor"]
    now = datetime.now(UTC)
    for r in saved:
        assert abs(datetime.fromisoformat(r["created_at"]) - now) < timedelta(minutes=1)


def test_SM06_the_repository_reads_messages_back_in_order(user, scope) -> None:
    prep = UUID(scope["prep"])
    repo(user).add_messages(prep, [("user", "หนึ่ง"), ("tutor", "สอง")])
    repo(user).add_messages(prep, [("user", "สาม"), ("tutor", "สี่")])

    assert repo(user).recent_messages(prep, 2) == [
        ("user", "หนึ่ง"),
        ("tutor", "สอง"),
        ("user", "สาม"),
        ("tutor", "สี่"),
    ]


def test_SM06_the_service_role_keeps_its_own_time(admin, user, scope) -> None:
    # the trigger only rules the user's writes (as in 0014 and 0015): seeds and repairs keep theirs
    old = datetime(2000, 1, 1, tzinfo=UTC)
    row = {
        "tenant_id": user.tenant_id,
        "user_id": user.user_id,
        "exam_prep_id": scope["prep"],
        "role": "user",
        "content": "seed",
        "created_at": old.isoformat(),
    }
    saved = (
        admin.table("scope_messages")
        .select("created_at")
        .eq("id", _insert(admin, "scope_messages", row))
    )
    assert datetime.fromisoformat(saved.execute().data[0]["created_at"]) == old
