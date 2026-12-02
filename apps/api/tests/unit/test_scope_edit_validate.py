"""Scope edit by chat, the pure part: keys, checks, the new state, patches, change rows and
the retry message (specs/features/scope/scope-edit-chat.md §2.1 item 3, §2.2, §2.2a, §2.3
items 1-7, §2.6, §2.7 · AC-2 to AC-8, AC-10, AC-12 to AC-18, AC-12c).

No I/O. Limits come from config/ai.yaml → guards (never literals).

Interfaces these tests expect, in `app/domain/scope_edit.py` (to be built by /implement-feature):
- `EditTopic(id, name, order, importance, importance_source, importance_reason, status, origin,
  prereq_ids=(), signal_r=None, source_label="")` (frozen dataclass)
- `EditSkill(id, topic_id, name, exam_freq, excluded)` (frozen dataclass)
- `Action(op, topic, value, reason)` (frozen dataclass; what A8 returns, not checked yet)
- `keys_of(topics, skills) -> Keys` · `Keys.topics: dict[str, UUID]` (`t1`.. by `order`),
  `Keys.skills: dict[str, UUID]` (`t1.s1`.. by `exam_freq` desc, then name)
- `plan_edit(topics, skills, keys, actions, guards, new_id) -> EditPlan | Refusal`
  - `EditPlan.topics` (every topic after the edit, by `order`), `.skills`, `.changes`
    (`Change(topic_id, op, before, after, reason, actor)`), `.recompute` (bool)
  - `Refusal(reason, name=None)`; reason in `unknown_topic`, `unknown_skill`, `topic_excluded`,
    `duplicate_name`, `name_too_long`, `empty_name`, `invalid`
- `patches(before, after) -> list[tuple[UUID, dict]]` (topic id, the changed `ScopeTopic`
  fields; importance is the wire field `stars` · spec §10 item 1 (ข))
- `retry_message(refusal) -> str` and `RETRY_MESSAGE` (wording is May's: tests check which
  message, not the words)
"""

import uuid
from dataclasses import replace
from typing import Any

import pytest

from app.domain.scope_edit import (
    RETRY_MESSAGE,
    Action,
    EditPlan,
    EditSkill,
    EditTopic,
    Refusal,
    keys_of,
    patches,
    plan_edit,
    retry_message,
)
from app.settings import get_settings

GUARDS = get_settings().ai.guards
NAME_CAP = GUARDS.max_topic_name_chars
REASON_CAP = GUARDS.max_scope_reason_chars

LIMIT = EditTopic(uuid.uuid4(), "ลิมิต", 1, 2, "computed", "ออกบางปี", "draft", "doc")
FACTOR = EditTopic(uuid.uuid4(), "แยกตัวประกอบ", 2, 3, "computed", "ออกทุกปี", "draft", "doc")
GRAPH = EditTopic(uuid.uuid4(), "กราฟ", 3, 0, "computed", "ไม่อยู่ในขอบเขต", "excluded", "doc")
SERIES = EditTopic(uuid.uuid4(), "อนุกรม", 4, 1, "computed", "ไม่เคยออก", "draft", "doc")
TOPICS = [LIMIT, FACTOR, GRAPH, SERIES]

CUBE = EditSkill(uuid.uuid4(), FACTOR.id, "กำลังสาม", 1, False)
SQUARE = EditSkill(uuid.uuid4(), FACTOR.id, "ผลต่างกำลังสอง", 4, False)
GROUP = EditSkill(uuid.uuid4(), FACTOR.id, "จับกลุ่ม", 4, True)
SKILLS = [CUBE, SQUARE, GROUP]

NEW_ID = uuid.uuid4()


def plan(*actions: Action, topics=TOPICS, skills=SKILLS) -> EditPlan | Refusal:
    return plan_edit(topics, skills, keys_of(topics, skills), list(actions), GUARDS, lambda: NEW_ID)


def ok(*actions: Action, **kw: Any) -> EditPlan:
    result = plan(*actions, **kw)
    assert isinstance(result, EditPlan), result
    return result


def refused(*actions: Action, **kw: Any) -> Refusal:
    result = plan(*actions, **kw)
    assert isinstance(result, Refusal), result
    return result


def by_id(p: EditPlan) -> dict[uuid.UUID, EditTopic]:
    return {t.id: t for t in p.topics}


def act(op: str, topic: str | None = None, value: Any = None, reason: str | None = None) -> Action:
    return Action(op=op, topic=topic, value=value, reason=reason)


# --- keys (§2.1 item 3 · §10 item 6) --------------------------------------------------------


def test_SM06_topic_keys_follow_order_and_skill_keys_follow_exam_freq_then_name() -> None:
    keys = keys_of(list(reversed(TOPICS)), SKILLS)
    assert keys.topics == {"t1": LIMIT.id, "t2": FACTOR.id, "t3": GRAPH.id, "t4": SERIES.id}
    # FACTOR is t2: exam_freq 4 (จับกลุ่ม, ผลต่างกำลังสอง by name) then 1 (กำลังสาม)
    assert keys.skills == {"t2.s1": GROUP.id, "t2.s2": SQUARE.id, "t2.s3": CUBE.id}


# --- the new state (§2.3 items 1-7) -----------------------------------------------------------


@pytest.mark.parametrize(
    ("reason", "expected"),
    [("อาจารย์เน้นมาก", "คุณบอกว่าอาจารย์เน้นมาก"), (None, "คุณปรับเอง")],
)
def test_SM07_set_importance_is_the_users_with_the_reason_template(reason, expected) -> None:
    # AC-1 (state part) · §10 item 9
    p = ok(act("set_importance", "t1", 3, reason))
    limit = by_id(p)[LIMIT.id]
    assert (limit.importance, limit.importance_source, limit.importance_reason) == (
        3,
        "user",
        expected,
    )
    assert p.recompute
    [change] = p.changes
    assert (change.topic_id, change.op, change.actor) == (LIMIT.id, "set_importance", "user")
    assert (change.before, change.after, change.reason) == (
        {"importance": 2},
        {"importance": 3},
        reason,
    )


def test_SM07_exclude_sets_status_and_importance_zero_together() -> None:
    # AC-2
    p = ok(act("exclude", "t2", reason="อาจารย์ไม่ออก"))
    factor = by_id(p)[FACTOR.id]
    assert (factor.status, factor.importance) == ("excluded", 0)
    [change] = p.changes
    assert (change.op, change.before, change.after) == (
        "exclude",
        {"importance": 3},
        {"importance": 0},
    )


def test_SM07_include_goes_back_to_draft_and_computed() -> None:
    # AC-3 (state part · the new importance comes from compute_importance, see
    # test_scope_edit_importance.py)
    p = ok(act("include", "t3"))
    graph = by_id(p)[GRAPH.id]
    assert (graph.status, graph.importance_source) == ("draft", "computed")
    assert p.recompute
    [change] = p.changes
    assert (change.op, change.before) == ("include", {"importance": 0})


def test_SM07_rename_trims_and_logs_names() -> None:
    # AC-4
    p = ok(act("rename", "t1", "  ลิมิตและความต่อเนื่อง "))
    assert by_id(p)[LIMIT.id].name == "ลิมิตและความต่อเนื่อง"
    [change] = p.changes
    assert (change.op, change.before, change.after) == (
        "rename",
        {"name": "ลิมิต"},
        {"name": "ลิมิตและความต่อเนื่อง"},
    )
    assert not p.recompute


def test_SM07_reorder_moves_one_topic_and_keeps_orders_contiguous() -> None:
    # AC-5
    p = ok(act("reorder", "t4", 1))
    assert [t.id for t in p.topics] == [SERIES.id, LIMIT.id, FACTOR.id, GRAPH.id]
    assert [t.order for t in p.topics] == [1, 2, 3, 4]
    [change] = p.changes  # only the topic the user moved
    assert (change.topic_id, change.before, change.after) == (SERIES.id, {"order": 4}, {"order": 1})


def test_SM07_add_topic_appends_a_user_topic() -> None:
    # AC-6 (state part)
    p = ok(act("add_topic", None, "อนุพันธ์ย่อย"))
    new = by_id(p)[NEW_ID]
    assert (new.name, new.origin, new.status, new.order, new.prereq_ids) == (
        "อนุพันธ์ย่อย",
        "user",
        "draft",
        len(TOPICS) + 1,
        (),
    )
    assert new.importance_source == "computed"
    assert p.recompute
    [change] = p.changes
    assert (change.topic_id, change.op, change.before) == (NEW_ID, "add_topic", None)
    assert change.after["name"] == "อนุพันธ์ย่อย"


def test_SM07_add_topic_with_an_importance_is_the_users() -> None:
    # AC-6b
    p = ok(act("add_topic", None, {"name": "อนุพันธ์ย่อย", "importance": 3}))
    new = by_id(p)[NEW_ID]
    assert (new.importance, new.importance_source) == (3, "user")
    assert p.changes[0].after == {"name": "อนุพันธ์ย่อย", "importance": 3}


@pytest.mark.parametrize(
    ("op", "skill", "excluded"), [("exclude_skill", CUBE, True), ("include_skill", GROUP, False)]
)
def test_SM12_skill_ops_flip_excluded_and_log_under_the_topic(op, skill, excluded) -> None:
    # AC-7
    key = {GROUP.id: "t2.s1", SQUARE.id: "t2.s2", CUBE.id: "t2.s3"}[skill.id]
    p = ok(act(op, key))
    assert {s.id: s.excluded for s in p.skills}[skill.id] is excluded
    assert [t for t in p.topics] == sorted(TOPICS, key=lambda t: t.order)  # topics unchanged
    [change] = p.changes
    assert (change.topic_id, change.op, change.before, change.after) == (
        FACTOR.id,
        op,
        {"skill_name": skill.name},
        {"skill_name": skill.name},
    )
    assert not p.recompute
    assert patches(TOPICS, p.topics) == []  # skills are not on the card (SM-12)


def test_SM07_actions_apply_in_order_and_patches_merge_per_topic() -> None:
    # AC-8
    p = ok(act("rename", "t1", "ลิมิตใหม่"), act("set_importance", "t1", 3, "เน้น"))
    assert [c.op for c in p.changes] == ["rename", "set_importance"]
    [(topic_id, changes)] = patches(TOPICS, p.topics)
    assert topic_id == LIMIT.id
    assert changes == {"name": "ลิมิตใหม่", "stars": 3, "reason": "คุณบอกว่าเน้น"}


@pytest.mark.parametrize(
    "action",
    [
        act("set_importance", "t1", 2),  # the same importance
        act("include", "t1"),  # not excluded
        act("exclude", "t3"),  # already excluded
        act("rename", "t1", "ลิมิต"),  # the same name
        act("reorder", "t1", 1),  # the same place
        act("exclude_skill", "t2.s1"),  # already excluded
        act("include_skill", "t2.s3"),  # not excluded
    ],
)
def test_SM07_an_action_that_changes_nothing_has_no_row_and_no_patch(action) -> None:
    # AC-10
    p = ok(action)
    assert p.changes == ()
    assert patches(TOPICS, p.topics) == []


def test_SM07_patch_of_a_new_topic_has_every_field_but_id() -> None:
    # §2.6 · §10 item 12: source_label "" like GET /scope
    p = ok(act("add_topic", None, {"name": "อนุพันธ์ย่อย", "importance": 2}))
    [(topic_id, changes)] = patches(TOPICS, p.topics)
    assert topic_id == NEW_ID
    assert changes == {
        "order": len(TOPICS) + 1,
        "name": "อนุพันธ์ย่อย",
        "stars": 2,
        "reason": "คุณปรับเอง",
        "source_label": "",
        "origin": "user",
    }


def test_SM07_reorder_patches_every_topic_whose_order_changed() -> None:
    # AC-5: one patch per moved card, in the new order
    p = ok(act("reorder", "t4", 1))
    assert patches(TOPICS, p.topics) == [
        (SERIES.id, {"order": 1}),
        (LIMIT.id, {"order": 2}),
        (FACTOR.id, {"order": 3}),
        (GRAPH.id, {"order": 4}),
    ]


# --- refusals (§2.2, §2.2a · AC-12 to AC-15, AC-12c) -----------------------------------------


@pytest.mark.parametrize(
    ("action", "reason"),
    [
        (act("set_importance", "t9", 3), "unknown_topic"),
        (act("exclude", None), "unknown_topic"),
        (act("rename", "t1.s1", "x"), "unknown_topic"),  # a skill key for a topic op
        (act("exclude_skill", "t2.s9"), "unknown_skill"),
        (act("exclude_skill", "t2"), "unknown_skill"),  # a topic key for a skill op
        (act("include_skill", "t1.s1"), "unknown_skill"),  # LIMIT has no skills
        (act("rename", "t1", "   "), "empty_name"),
        (act("add_topic", None, ""), "empty_name"),
        (act("delete", "t1"), "invalid"),  # not in the whitelist
        (act("set_importance", "t1", "3"), "invalid"),  # wrong type
        (act("exclude", "t1", reason="x" * (REASON_CAP + 1)), "invalid"),
    ],
)
def test_SM06_actions_that_fail_the_check(action, reason) -> None:
    # AC-12
    assert refused(action).reason == reason


@pytest.mark.parametrize("op", ["rename", "add_topic"])
def test_SM06_a_name_already_in_the_prep_is_refused_with_that_name(op) -> None:
    # AC-12, AC-12c: case and outer spaces do not make a name new
    topic = "t1" if op == "rename" else None
    r = refused(act(op, topic, "  แยกตัวประกอบ "))
    assert (r.reason, r.name) == ("duplicate_name", "แยกตัวประกอบ")


def test_SM06_one_bad_action_refuses_all_of_them() -> None:
    # AC-13
    assert refused(act("set_importance", "t1", 3), act("set_importance", "t9", 3)).reason == (
        "unknown_topic"
    )


def test_SM06_set_importance_of_an_excluded_topic_names_it() -> None:
    # AC-14, AC-12c · §10 item 7
    r = refused(act("set_importance", "t3", 2))
    assert (r.reason, r.name) == ("topic_excluded", GRAPH.name)


def test_SM06_include_then_set_importance_in_one_message_is_fine() -> None:
    # §10 item 7: two actions, two rows
    p = ok(act("include", "t3"), act("set_importance", "t3", 2, "อาจารย์บอก"))
    assert [c.op for c in p.changes] == ["include", "set_importance"]


@pytest.mark.parametrize(
    "actions",
    [
        (act("set_importance", "t1", 3), act("set_importance", "t1", 1)),
        (act("rename", "t1", "ก"), act("rename", "t1", "ข")),
        (act("exclude", "t1"), act("include", "t1")),  # both set the status
    ],
)
def test_SM06_two_actions_on_the_same_field_are_refused(actions) -> None:
    # AC-15 · fields: set_importance → importance · exclude / include → status · rename → name ·
    # reorder → order · skill ops → that skill
    assert refused(*actions).reason == "invalid"


def test_SM06_the_first_failing_action_gives_the_reason() -> None:
    # AC-12c
    r = refused(act("set_importance", "t3", 2), act("rename", "t9", "x"))
    assert r.reason == "topic_excluded"


# --- boundaries (AC-16 to AC-18) ---------------------------------------------------------------


@pytest.mark.parametrize(("value", "passes"), [(0, False), (1, True), (3, True), (4, False)])
def test_SM06_set_importance_range(value, passes) -> None:
    # AC-16 (t2 has importance 3, so 3 is a no-op that still passes)
    result = plan(act("set_importance", "t2", value))
    assert isinstance(result, EditPlan) is passes


@pytest.mark.parametrize(
    ("value", "passes"), [(0, False), (1, True), (len(TOPICS), True), (len(TOPICS) + 1, False)]
)
def test_SM06_reorder_range(value, passes) -> None:
    # AC-17
    result = plan(act("reorder", "t2", value))
    assert isinstance(result, EditPlan) is passes


@pytest.mark.parametrize(
    ("length", "passes"), [(NAME_CAP - 1, True), (NAME_CAP, True), (NAME_CAP + 1, False)]
)
def test_SM06_name_cap_counts_graphemes(length, passes) -> None:
    # AC-18: "ก่" is one grapheme of two code points
    name = "ก่" * length
    result = plan(act("rename", "t1", name))
    assert isinstance(result, EditPlan) is passes
    if not passes:
        assert result.reason == "name_too_long"


@pytest.mark.parametrize(
    ("length", "passes"), [(REASON_CAP - 1, True), (REASON_CAP, True), (REASON_CAP + 1, False)]
)
def test_SM06_reason_cap(length, passes) -> None:
    # AC-18
    result = plan(act("exclude", "t1", reason="ก" * length))
    assert isinstance(result, EditPlan) is passes


# --- the retry message (§2.2a) -----------------------------------------------------------------


def test_SM06_retry_message_per_reason() -> None:
    specific = {
        reason: retry_message(Refusal(reason, "ชื่อหัวข้อ"))
        for reason in (
            "unknown_topic",
            "unknown_skill",
            "topic_excluded",
            "duplicate_name",
            "name_too_long",
        )
    }
    assert len(set(specific.values())) == len(specific)  # each its own message
    assert RETRY_MESSAGE not in specific.values()
    assert "ชื่อหัวข้อ" in specific["topic_excluded"]
    assert "ชื่อหัวข้อ" in specific["duplicate_name"]
    for reason in ("empty_name", "invalid"):
        assert retry_message(Refusal(reason)) == RETRY_MESSAGE


def test_SM07_plan_leaves_the_input_untouched() -> None:
    before = list(TOPICS)
    ok(act("reorder", "t4", 1), act("rename", "t1", "ใหม่"))
    assert before == TOPICS
    assert replace(LIMIT) == LIMIT
