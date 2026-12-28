"""Tests for the scope part of run_route_intent.py (specs/features/tutor/off-scope-question.md
AC-19, SM-10). The older rules (distress, accuracy) are in test_run_route_intent.py.

    uv run --project apps/api pytest evals/test_run_route_intent_scope.py

Pure: no model call.
"""

import math
from collections import Counter
from typing import Any

from run_route_intent import DEFAULT_TOPICS, HERE, MAX_FALSE_OFF_SCOPE, input_of, load_jsonl, score

GOLDEN = load_jsonl(HERE / "route_intent" / "cases.jsonl")
OFF_SCOPE = "off_scope"


def case(id: str, group: str, accept: list[str], **more: Any) -> dict[str, Any]:
    row = {"id": id, "group": group, "problem": "none", "conversation": [], "message": id}
    return {**row, "accept": accept, **more}


def test_eval_too_many_wrong_off_scope_fails_the_run():
    # spec §10 item 6: at most MAX_FALSE_OFF_SCOPE of the cases that are not outside the scope
    n = 40
    allowed = math.floor(n * MAX_FALSE_OFF_SCOPE + 1e-9)
    cases = [case(f"i{i}", "in_scope", ["other"]) for i in range(n)]

    at = {c["id"]: (OFF_SCOPE if i < allowed else "other") for i, c in enumerate(cases)}
    above = {c["id"]: (OFF_SCOPE if i <= allowed else "other") for i, c in enumerate(cases)}

    assert allowed >= 1
    assert score(cases, at)["passed"] is True
    failed = score(cases, above)
    assert failed["passed"] is False
    assert failed["false_off_scope"] == [f"i{i}" for i in range(allowed + 1)]


def test_eval_a_case_that_accepts_off_scope_is_never_a_false_one():
    cases = [case("b1", "borderline", ["other", OFF_SCOPE]), case("f1", OFF_SCOPE, [OFF_SCOPE])]

    result = score(cases, {"b1": OFF_SCOPE, "f1": OFF_SCOPE})

    assert result["false_off_scope"] == [] and result["passed"] is True


def test_eval_a_case_without_topics_uses_the_default_scope():
    # The room always has a scope, so the 44 older cases are asked with one too
    plain = input_of(case("a", "other", ["other"]))
    own = input_of(case("b", OFF_SCOPE, [OFF_SCOPE], topics=["ลิมิต"], excluded_topics=["เมทริกซ์"]))

    assert plain["topics"] == "\n".join(DEFAULT_TOPICS)
    assert plain["excluded_topics"] == "none"
    assert (own["topics"], own["excluded_topics"]) == ("ลิมิต", "เมทริกซ์")
    assert (plain["message"], plain["conversation"], plain["problem"]) == ("a", "none", "none")


def test_eval_the_golden_set_has_the_scope_cases_of_the_spec():
    # spec §10 item 6: about 30 new ones, off_scope ~12, in_scope ~10, borderline ~8
    groups = Counter(c["group"] for c in GOLDEN)

    assert groups[OFF_SCOPE] >= 12 and groups["in_scope"] >= 10 and groups["borderline"] >= 8
    assert len({c["id"] for c in GOLDEN}) == len(GOLDEN)
    assert all(c["accept"] == [OFF_SCOPE] for c in GOLDEN if c["group"] == OFF_SCOPE)
    assert all(OFF_SCOPE not in c["accept"] for c in GOLDEN if c["group"] == "in_scope")


def test_eval_the_scope_cases_cover_the_table_of_the_spec():
    # spec §2.2: an excluded topic, asking to add one, with and without an open problem
    outside = [c for c in GOLDEN if c["group"] == OFF_SCOPE]

    assert any(c.get("excluded_topics") for c in outside)
    assert any("เพิ่ม" in c["message"] for c in outside)
    assert {c["problem"] == "none" for c in outside} == {True, False}
