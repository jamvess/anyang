"""Review findings of #188 (specs/features/scope/scope-edit-chat.md §10 item 16 · §2.2, §2.2a,
§2.3 items 2 and 8, §2.4, §2.5a · AC-31, AC-32, AC-35 · Junior 2026-12-02).

(a) an excluded topic keeps its old reason · (b) two messages in a row overwrite each other ·
(c) a topic deleted by ingestion during the AI call is re-inserted · (d) AI `true` becomes
importance 1 · (e) scope_messages time from the database clock. (b), (c) and (e) run against
Postgres in tests/integration/test_scope_edit_conflict_db.py; here are the parts without I/O and
the SQL of 0017 read as text.

Interfaces these tests expect (to be built by /implement-feature):
- `app/db/scope_edit.py` `ScopeConflictError`: `apply` raises it when apply_scope_edit refuses
  with PT409 (§2.5a item 2)
- `EditPlan.read_topics`, `EditPlan.read_skills` (default empty), filled by `plan_edit` with the
  state it planned from · `plan_rows` sends them as `p_expected` and marks `p_topics[].is_new`
- `Refusal("scope_changed")` with its own message in `retry_message` (§2.2a)
"""

import re
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.db.exam_preps import DbUnavailableError
from app.db.scope_edit import ScopeConflictError, get_scope_edit_repository, plan_rows
from app.domain.scope_edit import (
    RETRY_MESSAGE,
    Action,
    EditPlan,
    Refusal,
    importance_input,
    keys_of,
    plan_edit,
    retry_message,
    with_importance,
)
from app.domain.stars import REASON_EXCLUDED, compute_importance
from app.main import app
from app.models.scope_ai import ScopeAction, ScopeEditResult
from app.settings import get_settings
from tests.unit import test_scope_chat_api as chat_api
from tests.unit.test_room_problems_api import script
from tests.unit.test_scope_chat_api import (
    CUBE,
    FACTOR,
    LIMIT,
    FakeScopeEditRepo,
    a8,
    action,
    chat,
    facts,
    names,
    patches,
)
from tests.unit.test_tutor_reply_stream_api import tokens

client = chat_api.client
fake = chat_api.fake
repo = chat_api.repo
signed_in = chat_api.signed_in
edits = chat_api.edits

SETTINGS = get_settings()
GUARDS = SETTINGS.ai.guards
MIGRATIONS = Path(__file__).resolve().parents[4] / "supabase" / "migrations"


def plan_of(*actions: Action, **change: Any) -> EditPlan | Refusal:
    f = facts(**change)
    return plan_edit(
        f.topics, f.skills, keys_of(f.topics, f.skills), list(actions), GUARDS, uuid.uuid4
    )


def computed(plan: EditPlan, **change: Any) -> EditPlan:
    """What the room does after plan_edit when importance must be computed again."""
    f = facts(**change)
    results = compute_importance(
        importance_input(plan, f.page_counts), f.exams, f.appearances, SETTINGS.learning.stars
    )
    return with_importance(plan, results, f.topics)


# --- (a) an excluded topic gets the reason of an excluded topic (AC-31) ---------------------------


def test_SM07_an_excluded_topic_gets_the_excluded_reason_not_its_old_one() -> None:
    # FACTOR: importance 3 with reason "ออก 1 จาก 1 ชุด" → excluded, so 0 and REASON_EXCLUDED
    plan = plan_of(Action("exclude", "t2", None, None))
    assert isinstance(plan, EditPlan)

    after = {t.id: t for t in computed(plan).topics}

    assert after[FACTOR.id].importance == 0
    assert after[FACTOR.id].importance_reason == REASON_EXCLUDED


def test_SM07_a_topic_whose_importance_stays_keeps_its_reason() -> None:
    # the rule of §2.3 item 8 compares with the importance before the message: rename moves no
    # importance, so every reason stays as it was
    plan = plan_of(Action("rename", "t1", "ลิมิตและความต่อเนื่อง", None))
    assert isinstance(plan, EditPlan)

    after = {t.id: t for t in computed(plan).topics}

    assert after[FACTOR.id].importance_reason == FACTOR.importance_reason


def test_SM07_exclude_sends_the_new_reason_on_the_card(signed_in, fake, edits) -> None:
    script(fake, scope_edit=[a8("ตัดแยกตัวประกอบออกแล้ว", action("exclude", "t2"))])

    events = chat(signed_in, "ไม่ออกแยกตัวประกอบ")

    by_topic = {p["topic_id"]: p["changes"] for p in patches(events)}
    assert by_topic[str(FACTOR.id)] == {"stars": 0, "reason": REASON_EXCLUDED}


# --- (b), (c) a write that lost the race answers scope_changed (AC-32) ----------------------------


class ConflictRepo(FakeScopeEditRepo):
    def apply(self, prep_id: uuid.UUID, plan: EditPlan) -> None:
        raise ScopeConflictError("apply_scope_edit: the scope changed since it was read")


@pytest.fixture
def conflicting(signed_in) -> ConflictRepo:
    fake_repo = ConflictRepo()
    app.dependency_overrides[get_scope_edit_repository] = lambda: fake_repo
    return fake_repo


def test_SM07_a_conflict_answers_scope_changed_without_the_ai_reply(
    signed_in, fake, conflicting
) -> None:
    reply = "ดันลิมิตขึ้นให้แล้ว"
    script(fake, scope_edit=[a8(reply, action("set_importance", "t1", 3, "เน้น"))])

    events = chat(signed_in, "ลิมิตเน้น")

    said = retry_message(Refusal("scope_changed"))
    assert "scope_patch" not in names(events)
    assert "error" not in names(events)
    assert names(events)[-1] == "done"
    assert "".join(tokens(events)) == said
    assert conflicting.messages == [("user", "ลิมิตเน้น"), ("tutor", said)]


def test_SM07_scope_changed_has_its_own_message() -> None:
    said = retry_message(Refusal("scope_changed"))
    assert said and said != RETRY_MESSAGE


def test_SM07_a_conflict_is_not_a_database_outage() -> None:
    # the room tells them apart: an outage is an error event, a conflict is a retry message
    assert not issubclass(ScopeConflictError, DbUnavailableError)


# --- the state the plan was made from goes to the database (§2.5a items 1, 3, 6) ----------------


def test_SM07_plan_edit_keeps_the_state_it_planned_from() -> None:
    plan = plan_of(Action("rename", "t1", "ลิมิตใหม่", None))
    assert isinstance(plan, EditPlan)
    f = facts()
    assert set(plan.read_topics) == set(f.topics)
    assert set(plan.read_skills) == set(f.skills)


def test_SM07_plan_rows_sends_the_read_state_and_marks_new_topics() -> None:
    plan = plan_of(Action("add_topic", None, "อนุพันธ์ย่อย", None))
    assert isinstance(plan, EditPlan)
    plan = computed(plan)

    rows = plan_rows(plan)

    expected = rows["p_expected"]
    f = facts()
    by_id = {t["id"]: t for t in expected["topics"]}
    assert set(by_id) == {str(t.id) for t in f.topics}
    limit = by_id[str(LIMIT.id)]
    assert limit == {
        "id": str(LIMIT.id),
        "name": LIMIT.name,
        "order_index": LIMIT.order,
        "importance": LIMIT.importance,
        "importance_reason": LIMIT.importance_reason,
        "importance_source": LIMIT.importance_source,
        "status": LIMIT.status,
        "prereq_ids": [],
    }
    assert by_id[str(FACTOR.id)]["prereq_ids"] == [str(LIMIT.id)]
    assert expected["skills"] == [{"id": str(CUBE.id), "excluded": CUBE.excluded}]
    new = [t for t in rows["p_topics"] if t["is_new"]]
    assert [t["name"] for t in new] == ["อนุพันธ์ย่อย"]
    assert all(not t["is_new"] for t in rows["p_topics"] if t["id"] in by_id)


def test_SM07_a_plan_without_a_read_state_sends_null() -> None:
    # §2.5a item 6: plans built by hand (the reviewed integration tests) keep 0013's behaviour
    plan = plan_of(Action("rename", "t1", "ลิมิตใหม่", None))
    assert isinstance(plan, EditPlan)
    bare = replace(plan, read_topics=(), read_skills=())
    assert plan_rows(bare)["p_expected"] is None


# --- (d) true is not importance 1 (AC-35) ---------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        {"op": "set_importance", "topic": "t1", "value": True},
        {"op": "reorder", "topic": "t1", "value": True},
        {"op": "add_topic", "value": {"name": "x", "importance": True}},
    ],
)
def test_SM06_the_schema_keeps_true_as_true(raw: dict[str, Any]) -> None:
    value = ScopeAction.model_validate(raw).value
    found = value["importance"] if isinstance(value, dict) else value
    assert found is True


def test_SM06_the_schema_keeps_true_from_json() -> None:
    result = ScopeEditResult.model_validate_json(
        '{"reply": "ok", "actions": [{"op": "set_importance", "topic": "t1", "value": true}]}'
    )
    assert result.actions[0].value is True


@pytest.mark.parametrize(
    "act",
    [
        action("set_importance", "t1", True),
        action("reorder", "t1", True),
        action("add_topic", None, {"name": "อนุพันธ์ย่อย", "importance": True}),
    ],
)
def test_SM06_true_from_the_ai_is_refused_with_the_generic_message(
    signed_in, fake, edits, act
) -> None:
    script(fake, scope_edit=[a8("ปรับให้แล้ว", act)])

    events = chat(signed_in, "ลิมิตสำคัญ")

    assert "scope_patch" not in names(events)
    assert "".join(tokens(events)) == RETRY_MESSAGE
    assert edits.applied == []


def test_SM06_an_int_value_still_passes(signed_in, fake, edits) -> None:
    script(fake, scope_edit=[a8("ได้เลย", action("set_importance", "t1", 2, None))])
    chat(signed_in, "ลิมิตสำคัญปานกลาง")
    [plan] = edits.applied
    assert {t.id: t.importance for t in plan.topics}[LIMIT.id] == 2


# --- 0017 read as text (§2.4, §2.5a · the behaviour is in the integration tests) -----------------


def sql() -> str:
    [path] = MIGRATIONS.glob("0017_*.sql")
    return re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8")).lower()


def _function(text: str, name: str) -> str:
    body = text[text.index(f"function public.{name}(") :]
    return body[: body.index("$$;", body.index("$$") + 2) + 3]


def test_SA06_the_new_apply_scope_edit_still_runs_as_the_caller() -> None:
    text = sql()
    body = _function(text, "apply_scope_edit")
    assert "security invoker" in body
    assert "security definer" not in text


def test_SM07_apply_scope_edit_locks_the_prep_and_refuses_with_PT409() -> None:
    body = _function(sql(), "apply_scope_edit")
    assert "p_expected jsonb default null" in body
    assert re.search(r"from public\.exam_preps[^;]*for update", body)
    assert "'pt409'" in body
    assert "40001" not in body  # PostgREST retries it (0016)


def test_SM07_the_old_signature_is_dropped() -> None:
    text = sql()
    assert re.search(
        r"drop function if exists public\.apply_scope_edit\(uuid, jsonb, jsonb, jsonb\)", text
    )
    assert re.search(
        r"grant execute on function public\.apply_scope_edit\(uuid, jsonb, jsonb, jsonb, jsonb\)"
        r" to authenticated",
        text,
    )


def test_SM06_scope_messages_time_comes_from_the_database() -> None:
    text = sql()
    assert re.search(r"add column seq bigint generated always as identity", text)
    body = _function(text, "scope_messages_db_clock")
    assert "new.created_at := now()" in body
    assert re.search(r"before insert on public\.scope_messages", text)
