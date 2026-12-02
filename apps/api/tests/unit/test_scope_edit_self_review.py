"""Self-review of #188 (`/code-review`, specs/features/scope/scope-edit-chat.md §10 item 17 ·
§2.1 items 3-4, §2.2, §2.3 item 9 · AC-37 to AC-40 · Junior 2026-12-02).

1. A8 runs inside `ai_call_context`, so it has its `ai_calls` row (AI-04) · 7. skills reach A8 in
the order of their keys · 4. a reordered topic whose importance moves gets a `system` row ·
5. `exclude` touches importance too, so `set_importance` + `exclude` of one topic is ambiguous.

No new interfaces: these tests use those of test_scope_chat_api.py, test_scope_edit_importance.py
and test_scope_edit_validate.py.
"""

import uuid
from typing import Any

import pytest

from app.ai.call_context import current_call_context
from app.ai.providers.base import ProviderRequest
from app.domain.scope_edit import RETRY_MESSAGE, Action, EditSkill, patches
from tests.unit import test_scope_chat_api as chat_api
from tests.unit import test_scope_edit_importance as importance
from tests.unit import test_scope_edit_validate as validate
from tests.unit.test_room_problems_api import block, requests, script
from tests.unit.test_room_sessions_api import USER
from tests.unit.test_scope_chat_api import FACTOR, a8, action, chat, facts, names
from tests.unit.test_tutor_reply_stream_api import tokens

client = chat_api.client
fake = chat_api.fake
repo = chat_api.repo
signed_in = chat_api.signed_in
edits = chat_api.edits

STARS = importance.STARS


# --- 1. the A8 call is logged for the user of the token (AC-37) ----------------------------------


def test_SM06_the_a8_call_runs_in_the_ai_call_context_of_the_token(signed_in, fake, edits) -> None:
    seen: list[Any] = []

    def respond(request: ProviderRequest) -> str:
        context = current_call_context()
        seen.append(context and (context.tenant_id, context.user_id))
        return a8("ได้เลย")

    script(fake, scope_edit=[respond])

    chat(signed_in, "ลิมิตออกไหม")

    assert seen == [(USER.tenant_id, USER.user_id)]


# --- 7. skills in the order of their keys (AC-38) ------------------------------------------------


def test_SM06_skills_reach_a8_in_key_order_t1_s2_before_t1_s10(signed_in, fake, edits) -> None:
    # FACTOR is t2; exam_freq falls one by one, so the keys are t2.s1 .. t2.s11 in this order
    skills = [
        EditSkill(uuid.uuid4(), FACTOR.id, f"ทักษะ {n:02d}", 20 - n, False) for n in range(1, 12)
    ]
    edits.preps[chat_api.PREP_ID] = facts(skills=skills)
    script(fake, scope_edit=[a8("ได้เลย")])

    chat(signed_in, "มีทักษะอะไรบ้าง")

    [request] = requests(fake, "scope_edit")
    shown = [
        line.split("·")[0].strip()
        for line in block(request, "topics").splitlines()
        if line.strip().startswith("t2.s")
    ]
    assert shown == [f"t2.s{n}" for n in range(1, 12)]


# --- 4. a reordered topic whose importance moves gets a system row (AC-39) ----------------------


def test_SM07_a_reordered_topic_whose_importance_moves_gets_a_system_row() -> None:
    # BASICS (t1) is the prerequisite of LIMIT (t2): LIMIT to ★★★ lifts BASICS
    # (compute-importance.md AC-13), and BASICS is also moved in the same message
    p = importance.edit(
        Action("reorder", "t1", 2, None), Action("set_importance", "t2", 3, "อาจารย์เน้น")
    )

    basics = importance.topic(p, importance.BASICS.id)
    assert basics.importance == STARS.prerequisite_of_three_star_gets
    rows = [(c.op, c.before, c.after, c.actor) for c in p.changes if c.topic_id == basics.id]
    assert ("reorder", {"order": 1}, {"order": 2}, "user") in rows
    assert (
        "set_importance",
        {"importance": importance.BASICS.importance},
        {"importance": STARS.prerequisite_of_three_star_gets},
        "system",
    ) in rows
    changed = dict(patches(importance.TOPICS, p.topics))
    assert changed[basics.id]["stars"] == STARS.prerequisite_of_three_star_gets


def test_SM07_a_reordered_topic_whose_importance_stays_gets_no_system_row() -> None:
    p = importance.edit(Action("reorder", "t1", 2, None))
    assert [c.actor for c in p.changes] == ["user"]


# --- 5. exclude touches importance (AC-40) --------------------------------------------------------


@pytest.mark.parametrize(
    "actions",
    [
        (validate.act("set_importance", "t1", 3, "เน้น"), validate.act("exclude", "t1")),
        (validate.act("exclude", "t1"), validate.act("set_importance", "t1", 3, "เน้น")),
    ],
)
def test_SM06_set_importance_and_exclude_of_one_topic_are_refused(actions) -> None:
    validate.refused(*actions)


def test_SM06_set_importance_then_exclude_is_refused_with_the_generic_message() -> None:
    r = validate.refused(
        validate.act("set_importance", "t1", 3, "เน้น"), validate.act("exclude", "t1")
    )
    assert r.reason == "invalid"


def test_SM06_set_importance_and_exclude_in_the_room_change_nothing(signed_in, fake, edits) -> None:
    script(
        fake,
        scope_edit=[
            a8("ปรับแล้ว", action("set_importance", "t1", 3, "เน้น"), action("exclude", "t1"))
        ],
    )

    events = chat(signed_in, "ลิมิตเน้นแต่ตัดออก")

    assert "scope_patch" not in names(events)
    assert "".join(tokens(events)) == RETRY_MESSAGE
    assert edits.applied == []


def test_SM06_include_then_set_importance_still_passes() -> None:
    # §10 item 7 is unchanged: include touches the status only
    p = validate.ok(
        validate.act("include", "t3"), validate.act("set_importance", "t3", 2, "อาจารย์บอก")
    )
    assert [c.op for c in p.changes] == ["include", "set_importance"]


def test_SM06_exclude_alone_still_passes() -> None:
    p = validate.ok(validate.act("exclude", "t1"))
    assert [c.op for c in p.changes] == ["exclude"]
