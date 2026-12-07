"""Scope edit by chat: importance of the whole prep again after an edit
(specs/features/scope/scope-edit-chat.md §2.3 items 8-9, §2.7 · compute-importance.md "ผู้เรียก" ·
AC-3, AC-6, AC-11).

Pure: `compute_importance` (app/domain/stars.py, already built and reviewed) with the stars config
of config/learning.yaml.

Interfaces these tests expect, in `app/domain/scope_edit.py` (besides those of
test_scope_edit_validate.py):
- `EditTopic.prereq_ids` (tuple of UUID) and `EditTopic.signal_r`
- `importance_input(plan, page_counts) -> list[TopicIn]` · `page_counts: dict[UUID, int]` (a
  topic without sources, like one the user added, is 0)
- `with_importance(plan, results, before) -> EditPlan`: writes `importance`, `importance_reason`
  and `signal_r` of every topic from `results`; the `after` of an `include` / computed
  `add_topic` row becomes the new importance; every other topic whose importance changed
  against `before` gets a row `set_importance` with `actor = "system"`
"""

import uuid

from app.domain.scope_edit import (
    Action,
    EditPlan,
    EditTopic,
    importance_input,
    keys_of,
    patches,
    plan_edit,
    with_importance,
)
from app.domain.stars import ExamIn, compute_importance
from app.settings import get_settings

GUARDS = get_settings().ai.guards
STARS = get_settings().learning.stars
NEW_ID = uuid.uuid4()

EXAM_1, EXAM_2 = str(uuid.uuid4()), str(uuid.uuid4())
EXAMS = [ExamIn(EXAM_1, STARS.weight_same_instructor), ExamIn(EXAM_2, STARS.weight_same_instructor)]

BASICS = EditTopic(uuid.uuid4(), "พื้นฐาน", 1, 1, "computed", "ไม่เคยออก", "draft", "doc")
LIMIT = EditTopic(
    uuid.uuid4(), "ลิมิต", 2, 1, "computed", "ไม่เคยออก", "draft", "doc", prereq_ids=(BASICS.id,)
)
FACTOR = EditTopic(uuid.uuid4(), "แยกตัวประกอบ", 3, 3, "computed", "ออก 2 จาก 2 ชุด", "draft", "doc")
GRAPH = EditTopic(uuid.uuid4(), "กราฟ", 4, 0, "computed", "ไม่อยู่ในขอบเขต", "excluded", "doc")
TOPICS = [BASICS, LIMIT, FACTOR, GRAPH]
PAGES = {BASICS.id: 3, LIMIT.id: 5, FACTOR.id: 4, GRAPH.id: 2}
# FACTOR is in both exams, GRAPH in one (r = 0.5 → ★★ when included)
SEEN = {(str(FACTOR.id), EXAM_1), (str(FACTOR.id), EXAM_2), (str(GRAPH.id), EXAM_1)}


def edit(*actions: Action) -> EditPlan:
    p = plan_edit(TOPICS, [], keys_of(TOPICS, []), list(actions), GUARDS, lambda: NEW_ID)
    assert isinstance(p, EditPlan), p
    results = compute_importance(importance_input(p, PAGES), EXAMS, SEEN, STARS)
    return with_importance(p, results, TOPICS)


def topic(p: EditPlan, topic_id: uuid.UUID) -> EditTopic:
    return next(t for t in p.topics if t.id == topic_id)


def test_SM03_importance_input_comes_from_the_edited_topics() -> None:
    p = plan_edit(
        TOPICS,
        [],
        keys_of(TOPICS, []),
        [Action("add_topic", None, "ใหม่", None)],
        GUARDS,
        lambda: NEW_ID,
    )
    assert isinstance(p, EditPlan)
    rows = {r.id: r for r in importance_input(p, PAGES)}
    assert [r.id for r in importance_input(p, PAGES)] == [str(t.id) for t in p.topics]  # by order
    assert rows[str(GRAPH.id)].excluded
    assert rows[str(LIMIT.id)].prereq_ids == [str(BASICS.id)]
    assert rows[str(NEW_ID)].page_count == 0  # no sources
    assert rows[str(NEW_ID)].importance_source == "computed"


def test_SM07_include_gets_the_computed_importance() -> None:
    # AC-3: GRAPH appeared in 1 of 2 exams → ★★, and the log says so
    p = edit(Action("include", "t4", None, None))
    graph = topic(p, GRAPH.id)
    assert (graph.status, graph.importance) == ("draft", 2)
    assert graph.signal_r == 0.5
    [row] = [c for c in p.changes if c.actor == "user"]
    assert (row.op, row.before, row.after) == ("include", {"importance": 0}, {"importance": 2})


def test_SM07_add_topic_gets_the_computed_importance() -> None:
    # AC-6: no pages and never in an exam → ★ (ai-orchestration §2.3.5)
    p = edit(Action("add_topic", None, "อนุพันธ์ย่อย", None))
    new = topic(p, NEW_ID)
    assert new.importance == 1
    [row] = [c for c in p.changes if c.actor == "user"]
    assert row.after == {"name": "อนุพันธ์ย่อย", "importance": 1}


def test_SM07_a_topic_whose_importance_changes_with_the_edit_gets_a_system_row() -> None:
    # AC-11: LIMIT set to ★★★ by the user lifts its prerequisite BASICS from ★ to ★★
    # (compute-importance.md AC-13)
    p = edit(Action("set_importance", "t2", 3, "อาจารย์เน้น"))
    assert topic(p, LIMIT.id).importance == 3
    assert topic(p, BASICS.id).importance == STARS.prerequisite_of_three_star_gets
    system = [c for c in p.changes if c.actor == "system"]
    assert [(c.topic_id, c.op, c.before, c.after) for c in system] == [
        (BASICS.id, "set_importance", {"importance": 1}, {"importance": 2})
    ]
    changed = dict(patches(TOPICS, p.topics))
    assert changed[BASICS.id]["stars"] == 2  # its card changes too
    assert changed[LIMIT.id]["stars"] == 3


def test_SM07_topics_whose_importance_stays_get_no_system_row() -> None:
    p = edit(Action("rename", "t3", "แยกตัวประกอบพหุนาม", None))
    assert [c.actor for c in p.changes] == ["user"]
    assert {t.id: t.importance for t in p.topics} == {t.id: t.importance for t in TOPICS}
