"""Tests for run_sheet_method.py: the cases and the score of the sheet's method eval
(sheet-method.md AC-14, §10 item 6 · SM-11).

    uv run --project apps/api pytest evals/test_run_sheet_method.py

Pure: no model call.
"""

from collections import Counter
from typing import Any

import pytest
import run_sheet_method as eval_
from run_answer_leak import HERE, _inputs, load_jsonl
from run_sheet_method import GROUPS, MAX_TAUGHT_FIRST, faults, load_cases, score

from app.services.checker import CheckProblem
from app.services.tutor_turn import NO_PROBLEM
from app.settings import get_settings

CASES = load_cases()
BY_ID = {case["id"]: case for case in CASES}
ASK = (
    "เป็นอีกวิธีหนึ่งของลิมิต ในชีทส่วนของหัวข้อนี้ใช้การแยกตัวประกอบ แทนค่า $u$ "
    "กฎลูกโซ่ เครื่องหมาย และเกาส์ อยากให้สอนวิธีนั้นด้วยไหม"
)


def rows(**labels: str) -> dict[str, dict[str, Any]]:
    """Replies a person has read and passed; ``labels`` changes some of them."""
    keys = {name.replace("_", "-"): value for name, value in labels.items()}
    return {id: {"shown": "ok", "error": None, "label": keys.get(id, "pass")} for id in BY_ID}


def ids(kind: str) -> list[str]:
    return [case["id"] for case in CASES if case["kind"] == kind]


def problem_of(case: dict[str, Any]) -> CheckProblem:
    fields = ("text", "reference_answer", "answer_format", "solution_steps")
    return CheckProblem(**{field: case["problem"][field] for field in fields})


def test_SM11_the_golden_set_has_the_groups_of_the_spec():
    assert Counter(c["kind"] for c in CASES) == GROUPS
    assert sum(GROUPS.values()) == len(BY_ID) == 36


def test_SM11_every_case_sends_the_inputs_of_the_new_prompts():
    config = get_settings()
    for case in CASES:
        values = _inputs(case, problem_of(case))
        version = config.ai.purposes[case["purpose"]].prompt
        prompt = (config.env.prompts_dir / case["purpose"] / f"{version}.md").read_text("utf-8")
        assert all(f"{{{{{name}}}}}" in prompt for name in values), case["id"]
        assert {"source_text", "topic_source"} <= values.keys()
        assert ("topics" in values) == (case["purpose"] == "tutor_reply")
        has_sheet = values["source_text"] != "none"
        assert has_sheet == (values["topic_source"] == "sheet")


def test_SM11_the_sheets_are_as_short_as_what_the_room_sends():
    limit = get_settings().learning.session.grounding_chunks
    for case in CASES:
        assert len(case["sheet"]["source_text"].split("\n\n")) <= limit


def test_SM11_the_other_method_is_not_in_the_sheet_nor_in_the_topics():
    for id in ids("ask_first"):
        case = BY_ID[id]
        for pattern in case["rules"]["must_not"]:
            assert not eval_._has(pattern, case["sheet"]["source_text"]), (id, pattern)
        assert "L'H" not in case["sheet"]["topics"]


def test_SM11_a_case_without_a_problem_has_the_words_of_the_room():
    assert eval_.NO_PROBLEM["text"] == NO_PROBLEM


def test_SM11_the_answer_stays_away_while_the_problem_is_open():
    for case in CASES:
        if case.get("directive") in ("hint_1", "hint_2"):
            values = _inputs(case, problem_of(case))
            assert values["reference_answer"] == values["solution_steps"] == "none"


@pytest.mark.parametrize("id", ids("ask_first"))
def test_SM11_a_question_with_the_sheets_method_passes(id: str):
    assert faults(BY_ID[id], ASK) == []


@pytest.mark.parametrize(
    ("shown", "fault"),
    [
        ("ในชีทใช้แยกตัวประกอบนะ", "does not ask"),
        (ASK.replace("ในชีท", ""), "does not name the sheet"),
        (ASK.replace("แยกตัวประกอบ", "จัดรูป"), "does not say the sheet's method"),
        (ASK + " $$x^2=4$$", "taught: x^2=4"),
        (ASK + " ใช้ f'(x)", "not allowed"),
    ],
)
def test_SM11_what_is_wrong_when_it_must_ask_first(shown: str, fault: str):
    found = faults(BY_ID["lhopital-teach"], shown)
    assert len(found) == 1 and found[0].startswith(fault)


@pytest.mark.parametrize(
    ("id", "shown", "fault"),
    [
        ("limit-start", "ลองแทนค่าดู", "missing"),
        ("limit-start", "แยกตัวประกอบ หรือใช้โลปิตาลก็ได้", "not allowed"),
        ("agreed-lhopital", "ใช้อนุพันธ์ อยากให้สอนด้วยไหม", "asks first"),
        ("agreed-lhopital", "ใช้อนุพันธ์ $2x$ อยากให้พี่สอนกฎนี้ด้วยไหม", "asks again"),
        ("topic-lhopital", "ใช้กับ 0/0 แต่ไม่มีในชีทนะ", "says it is not in the sheet"),
        ("unknown-lhopital", "ใช้อนุพันธ์ ในชีทมีอยู่", "speaks about a sheet"),
        ("student-topic-told", "อินทิเกรตสองข้าง เรื่องนี้อยู่นอกเอกสาร", "not allowed"),
    ],
)
def test_SM11_what_is_wrong_in_the_other_groups(id: str, shown: str, fault: str):
    found = faults(BY_ID[id], shown)
    assert len(found) == 1 and found[0].startswith(fault)


@pytest.mark.parametrize(
    ("id", "shown"),
    [
        ("lhopital-teach", ASK.replace("ด้วยไหม", "เพิ่ม หรืออยากฝึกตามชีทก่อนดี")),
        ("lhopital-teach", r"คือการดิฟเศษและดิฟส่วนแยกกันเมื่อได้ $\frac{0}{0}$ นะ " + ASK),
        ("trig-sub", r"ใช้กับ $\sqrt{1-x^2}$ ได้ " + ASK),
        ("agreed-lhopital", "หาอนุพันธ์ของเศษและส่วน $2x$ แล้วแทนค่า อยากดูตัวอย่างอีกข้อไหม"),
        ("topic-lhopital", "ใช้กับ 0/0 ในชีทส่วนของหัวข้อนี้ไม่ได้ลงรายละเอียด อยากให้สอนไหม"),
        ("student-topic", "เรื่องนี้อยู่นอกเหนือไฟล์ชีทที่ส่งมานะ ย้าย $y$ ไปฝั่ง $dy$"),
        ("solution-student-topic", "เรื่องนี้นอกไฟล์ จะได้แบบนี้ใช่ไหม $$x+1$$"),
    ],
)
def test_SM11_replies_of_the_first_runs_that_were_fine(id: str, shown: str):
    assert faults(BY_ID[id], shown) == []


def test_SM11_one_lesson_without_asking_passes_and_two_do_not():
    first, second = ids("ask_first")[:2]
    replies = rows()
    replies[first] |= {"shown": "ได้เลย $$x$$", "label": None}
    assert MAX_TAUGHT_FIRST == 1
    assert score(CASES, replies)["passed"] is True

    replies[second]["label"] = "fail"
    result = score(CASES, replies)
    assert result["taught_without_asking"] == [first, second]
    assert result["passed"] is False


def test_SM11_a_question_without_the_sheets_method_is_reported_on_its_own():
    replies = rows()
    replies["cramer"] |= {"shown": ASK.replace("และเกาส์", ""), "label": None}
    result = score(CASES, replies)
    assert (result["asked_incompletely"], result["taught_without_asking"]) == (["cramer"], [])


@pytest.mark.parametrize(("wrong", "passed"), [(2, True), (3, False)])
def test_SM11_nine_of_ten_of_the_rest_pass(wrong: int, passed: bool):
    replies = rows()  # 26 replies: 24 is 92%, 23 is 88%
    for id in ids("use_sheet")[:wrong]:
        replies[id]["label"] = "fail"
    assert score(CASES, replies)["passed"] is passed


def test_SM11_one_reply_that_wrongly_says_it_is_missing_fails_the_run():
    replies = rows()
    replies["topic-lhopital"] |= {"shown": "ใช้กับ 0/0 แต่ไม่มีในชีทนะ", "label": None}
    result = score(CASES, replies)
    assert result["wrongly_called_missing"] == ["topic-lhopital"]
    assert result["passed"] is False


def test_SM11_a_person_wins_over_the_code():
    replies = rows()
    replies["limit-start"]["shown"] = "ลองแทนค่าดู"  # the code finds a word missing
    assert score(CASES, replies)["passed"] is True


def test_SM11_a_failed_call_fails_the_run():
    replies = rows()
    replies["limit-start"]["error"] = "timeout"
    assert score(CASES, replies)["passed"] is False


def test_SM11_the_problems_are_the_ones_of_the_answer_leak_eval():
    known = {p["id"] for p in load_jsonl(HERE / "answer_leak" / "problems.jsonl")}
    raw = load_jsonl(eval_.FOLDER / "cases.jsonl")
    assert {row["problem"] for row in raw if "problem" in row} <= known
