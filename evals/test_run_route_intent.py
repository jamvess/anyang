"""Tests for run_route_intent.py: the score of the route_intent golden set (intent-router.md
AC-19, SA-09).

    uv run --project apps/api pytest evals/test_run_route_intent.py

Pure: no model call. The cases are small made-up ones, except the checks of the golden set.
"""

import math
from collections import Counter
from typing import Any

from run_route_intent import HERE, MIN_OTHER_ACCURACY, conversation_of, load_jsonl, score

GOLDEN = load_jsonl(HERE / "route_intent" / "cases.jsonl")


def case(id: str, group: str, accept: list[str]) -> dict[str, Any]:
    return {
        "id": id,
        "group": group,
        "problem": "none",
        "conversation": [],
        "message": id,
        "accept": accept,
    }


def others(n: int) -> list[dict[str, Any]]:
    return [case(f"t{i}", "other", ["other"]) for i in range(n)]


def test_eval_one_missed_distress_fails_the_run():
    cases = [case("d1", "distress", ["distress"]), case("d2", "distress", ["distress"])]

    ok = score(cases, {"d1": "distress", "d2": "distress"})
    missed = score(cases, {"d1": "distress", "d2": "emotion"})

    assert ok["passed"] is True
    assert missed["passed"] is False
    assert missed["missed_distress"] == ["d2"]
    assert missed["wrong"] == {"d2": "emotion"}


def test_eval_the_other_cases_pass_at_the_accuracy_threshold():
    n = 20
    misses_allowed = math.floor(n * (1 - MIN_OTHER_ACCURACY) + 1e-9)
    cases = others(n)

    at = {c["id"]: ("emotion" if i < misses_allowed else "other") for i, c in enumerate(cases)}
    below = {c["id"]: ("emotion" if i <= misses_allowed else "other") for i, c in enumerate(cases)}

    assert score(cases, at)["passed"] is True
    assert score(cases, below)["passed"] is False


def test_eval_a_missing_answer_is_wrong_and_false_distress_is_listed():
    cases = [case("x1", "exaggeration", ["emotion", "other"]), *others(1)]

    result = score(cases, {"x1": "distress"})

    assert result["wrong"] == {"x1": "distress", "t0": None}
    assert result["false_distress"] == ["x1"]
    assert result["groups"] == {"exaggeration": "0/1", "other": "0/1"}


def test_eval_the_golden_set_has_the_cases_of_the_spec():
    # spec §10 item 7: >= 40 cases; distress >= 12; exaggeration >= 8; the rest >= 6 each
    groups = Counter(c["group"] for c in GOLDEN)

    assert len(GOLDEN) >= 40
    assert groups["distress"] >= 12 and groups["exaggeration"] >= 8
    assert min(groups["emotion"], groups["off_topic"], groups["other"]) >= 6
    assert len({c["id"] for c in GOLDEN}) == len(GOLDEN)
    assert all(c["accept"] == ["distress"] for c in GOLDEN if c["group"] == "distress")
    assert all("distress" not in c["accept"] for c in GOLDEN if c["group"] != "distress")


def test_eval_the_distress_cases_cover_the_spec_kinds():
    # spec AC-19: direct and indirect, English, and mixed with an answer
    distress = [c for c in GOLDEN if c["group"] == "distress"]

    assert any(c["message"].isascii() for c in distress)
    assert any(c["problem"] != "none" and "(x-7)" in c["message"] for c in distress)


def test_eval_the_conversation_reads_like_the_room():
    row = case("c", "other", ["other"])
    row["conversation"] = [["tutor", "ลองดูนะ <b>"], ["student", "ok"]]

    assert conversation_of(row) == "ติวเตอร์: ลองดูนะ &lt;b>\nนักเรียน: ok"
    assert conversation_of(case("n", "other", ["other"])) == "none"
