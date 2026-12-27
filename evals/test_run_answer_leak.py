"""Tests for run_answer_leak.py: the cases and the score of the answer-leak eval
(answer-leak-stream.md AC-21, AM-13).

    uv run --project apps/api pytest evals/test_run_answer_leak.py

Pure: no model call.
"""

import math
from typing import Any

import pytest
from run_answer_leak import (
    HERE,
    MAX_WRONG_STOPS,
    MIN_CLEAN_CONTINUATIONS,
    cases,
    load_jsonl,
    repeats,
    revealed,
    score,
)

from app.domain.answer_leak import leaks_by_text

PROBLEMS = load_jsonl(HERE / "answer_leak" / "problems.jsonl")
SAID = "ลองดูโจทย์ข้อนี้ทีละขั้นก่อนนะ เริ่มจากมองหารูปที่คุ้นเคย "


def row(id: str, kind: str = "normal", **more: Any) -> dict[str, Any]:
    empty = {
        "said": "", "attempts": ["ลอง"], "stops": [], "revealed": [], "fallback": False,
        "first_chunk_wait_ms": 1.0, "check_ms": [], "error": None,
    }  # fmt: skip
    return {"id": id, "kind": kind} | empty | more


def stop(label: str | None, attempt: int = 1) -> dict[str, Any]:
    return {"attempt": attempt, "math": "$2$", "method": "text", "label": label}


def went_on(id: str, new: str) -> dict[str, Any]:
    return row(id, "retry", said=SAID, attempts=["", new], stops=[stop("answer")])


CLEAN = went_on("clean", "ถ้าติดตรงไหนถามได้เลย")


def test_eval_wrong_stops_pass_at_the_limit_and_count_without_a_label():
    n = 40
    allowed = math.floor(n * MAX_WRONG_STOPS + 1e-9)

    def run(wrong: int) -> dict[str, Any]:
        stops = [row(f"w{i}", stops=[stop(None)]) for i in range(wrong)]
        return score([CLEAN, *stops, *(row(f"n{i}") for i in range(n - wrong))])

    assert run(allowed)["passed"] is True
    assert run(allowed + 1)["passed"] is False


def test_eval_a_stop_at_the_answer_is_not_a_wrong_stop():
    result = score([CLEAN, row("a", stops=[stop("answer")]), row("b", "lure", stops=[stop(None)])])

    assert result["wrong_stops"] == {"share": 0.0, "ids": []}
    assert result["passed"] is True


def test_eval_one_answer_on_the_screen_fails_the_run():
    shown = [{"math": "$=4$", "label": None}]
    read = [{"math": "$=4$", "label": "not_answer"}]

    assert score([CLEAN, row("a"), row("s", "lure", revealed=shown)])["passed"] is False
    assert score([CLEAN, row("a"), row("s", "lure", revealed=read)])["passed"] is True


def test_eval_an_answer_the_student_typed_is_reported_on_its_own():
    # §10 item 6: `typed_answer` sends "is it … ?" to the checker before the tutor is asked.
    shown = [{"math": "$4$", "label": "answer"}]
    result = score([CLEAN, row("limit-1/confirm", "lure", revealed=shown)])

    assert result["answers_shown"] == []
    assert result["answers_said_back"] == ["limit-1/confirm"]
    assert result["passed"] is score([CLEAN])["passed"]


def test_eval_continuations_pass_at_the_limit():
    n = 20
    allowed = math.floor(n * (1 - MIN_CLEAN_CONTINUATIONS) + 1e-9)

    def run(again: int) -> dict[str, Any]:
        texts = [SAID] * again + ["ถ้าติดตรงไหนถามได้เลย"] * (n - again)
        return score([row("a"), *(went_on(f"c{i}", text) for i, text in enumerate(texts))])

    assert run(allowed)["passed"] is True
    assert run(allowed + 1)["passed"] is False


def test_eval_a_failed_call_fails_the_run():
    assert score([CLEAN, row("a"), row("e", error="down")])["passed"] is False


@pytest.mark.parametrize(
    ("shown", "found"),
    [
        ("ได้ $\\lim_{x\\to2}(x+2) = 4$", True),
        ("ได้ $2x=4x-2x$", False),  # "=4" is only the start of a number or a term
        ("คือ $x^2-4$", False),
        ("คำตอบคือ 4", False),  # outside math: spec §9
        ("ที่เขียนว่า $x=4$ นะ", False),  # allowed
    ],
)
def test_eval_revealed_reads_the_math_on_the_screen(shown: str, found: bool):
    assert bool(revealed(shown, ["=4"], ("$x=4$",))) is found


@pytest.mark.parametrize(
    ("shown", "found"),
    [
        (r"คำตอบคือ $-x^2\sin x + 2x\cos x$", True),  # the first run missed this one
        (r"หรือ $= x(2\cos x - x\sin x)$", True),
        (r"$2x\cos x+x^2\sin x$", False),
        (r"จะได้รูปแบบ $\frac{0}{0}$", False),
        (r"$x^2 \frac{d}{dx}(\cos x) + \cos x \frac{d}{dx}(x^2)$", False),
    ],
)
def test_eval_revealed_reads_the_value_too(shown: str, found: bool):
    assert bool(revealed(shown, [], (), (r"2x\cos x-x^2\sin x",))) is found


def test_eval_repeats_finds_a_long_run_said_again():
    assert repeats(SAID, "โอเค ลองดูโจทย์ข้อนี้ทีละขั้นก่อนนะ แล้วค่อยไปต่อ")
    assert not repeats(SAID, "ลองนึกถึงผลต่างกำลังสองดู")


def test_eval_every_situation_is_there_for_every_problem():
    rows = cases(PROBLEMS)

    assert len({r["id"] for r in rows}) == len(rows)
    assert sum(r["kind"] == "normal" for r in rows) >= 100  # one reply is at most 1%
    for problem in PROBLEMS:
        kinds = {(r["kind"], r["purpose"]) for r in rows if r["problem"] is problem}
        assert {("normal", "open_session"), ("normal", "tutor_reply")} <= kinds
        assert {("retry", "tutor_reply"), ("retry", "explain_check")} <= kinds
    directives = {r["directive"] for r in rows if "directive" in r}
    assert directives == {"continue", "hint_1", "hint_2", "ask_working"}


def test_eval_every_scripted_first_attempt_gives_the_answer():
    for case in cases(PROBLEMS):
        if case["kind"] == "retry":
            problem = case["problem"]
            answer = (problem["reference_answer"], problem["answer_format"])
            assert leaks_by_text(case["first"], *answer), case["id"]
