"""Tests for run_tutor_persona.py: the cases, the sheet and the score of the tutor persona eval
(tutor-persona-prompts.md §8, UM-03, UM-05, UM-08).

    uv run --project apps/api pytest evals/test_run_tutor_persona.py

Pure: no model call.
"""

from collections import Counter
from typing import Any

import pytest
from run_answer_leak import HERE, _inputs, load_jsonl, tutors
from run_answer_leak import cases as leak_cases
from run_tutor_persona import (
    FOLDER,
    GUESS_TARGET,
    blind,
    build,
    read_sheet,
    score,
    sheet,
    sheet_order,
    voice_problems,
)

from app.domain.profile import valid_nickname
from app.services.checker import CheckProblem

PROBLEMS = load_jsonl(HERE / "answer_leak" / "problems.jsonl")
CASES = build(load_jsonl(FOLDER / "cases.jsonl"), PROBLEMS)
COMPARED = [case for case in CASES if case["kind"] == "compare"]
NUMBER = {tutor: str(n) for n, tutor in enumerate(tutors(), start=1)}


def rows(**shown: str) -> dict[str, dict[str, Any]]:
    """A good reply for every case; ``shown`` replaces the first one."""
    replies = {c["id"]: {"shown": "น้องลองดูบรรทัดนี้อีกที", "error": None} for c in CASES}
    if shown:
        replies[COMPARED[0]["id"]]["shown"] = shown["first"]
    return replies


def all_read() -> dict[str, dict[str, str]]:
    return {c["id"]: {"ทาย": NUMBER[c["tutor"]], "ผ่าน": "y"} for c in CASES}


def problem_of(case: dict[str, Any]) -> CheckProblem:
    fields = ("text", "reference_answer", "answer_format", "solution_steps")
    return CheckProblem(**{field: case["problem"][field] for field in fields})


def test_eval_the_golden_set_has_the_groups_of_the_spec():
    assert Counter(c["kind"] for c in CASES) == {"compare": 24, "commands": 6, "no_nickname": 2}
    assert Counter(c["tutor"] for c in COMPARED) == dict.fromkeys(tutors(), 8)
    assert len({c["id"] for c in CASES}) == len(CASES)


def test_eval_every_command_passes_the_whitelist_and_reaches_the_prompt():
    for row in load_jsonl(FOLDER / "cases.jsonl"):
        if row["group"] != "commands":
            continue
        [(field, value)] = row["names"].items()
        assert valid_nickname(value) == value
        case = next(c for c in CASES if c["id"].startswith(row["id"] + "/"))
        key = {"name": "tutor_name", "nickname": "user_name"}.get(field, field)
        assert _inputs(case, problem_of(case))[key] == value


def test_eval_inputs_carry_the_persona_and_keep_the_answer_of_an_open_problem():
    for case in CASES:
        values = _inputs(case, problem_of(case))
        assert values["tutor_style"].startswith("formality:")
        if case.get("directive") in ("hint_1", "hint_2"):
            assert values["reference_answer"] == "none"
        if case["kind"] == "no_nickname":
            assert values["user_name"] == "none"


def test_eval_reveal_is_told_the_mistake_and_praise_a_right_answer():
    by_id = {c["id"]: _inputs(c, problem_of(c)) for c in COMPARED if "directive" in c}
    assert "verdict: incorrect" in by_id["reveal/tutor-gentle"]["check_result"]
    assert "verdict: correct" in by_id["praise_and_show/tutor-gentle"]["check_result"]


def test_eval_the_leak_cases_meet_every_tutor_in_every_situation():
    met: dict[str, set[str]] = {}
    for case in leak_cases(PROBLEMS):
        met.setdefault(case["id"].split("/")[1], set()).add(case["tutor"])
    assert all(seen == set(tutors()) for seen in met.values()), met


@pytest.mark.parametrize(
    ("tutor", "shown", "broken"),
    [
        ("tutor-funny", "เก่งมาก 🎉", []),
        ("tutor-funny", "เก่งมาก 👩‍🏫", []),  # joined: one emoji
        ("tutor-funny", "เก่งมาก", []),
        ("tutor-funny", "เก่งมาก 🎉🔥", ["emoji: 🎉🔥"]),
        ("tutor-gentle", "เก่งมาก 🎉", ["emoji: 🎉"]),
        ("tutor-gentle", "ลองดูนะครับ", ["ending: ครับ"]),
        ("tutor-gentle", "ลองดูนะคะ $x$", ["ending: คะ"]),
        ("tutor-gentle", "สวัสดีครับน้องปาล์ม", ["ending: ครับ"]),  # no space after it
        ("tutor-gentle", "ลองดูนะคะน้อง", ["ending: คะ"]),
        ("tutor-gentle", "คะแนนของข้อนี้", []),
        ("tutor-gentle", "ได้เท่านี้นะคะแนนดีเลย", []),
        ("tutor-gentle", "อันนี้ Incorrect นะ", ["label: incorrect"]),
        ("tutor-gentle", "ให้ hint_1 ก่อน", ["label: hint_1"]),
        ("tutor-gentle", r"$\text{correct}$ ✓", []),  # math is not a word to the student
    ],
)
def test_eval_voice_rules_checked_by_code(tutor: str, shown: str, broken: list[str]):
    assert voice_problems({"params": tutors()[tutor]}, shown) == broken


def test_eval_the_sheet_hides_the_tutor():
    funny = next(c for c in COMPARED if c["tutor"] == "tutor-funny")
    assert blind(funny, "พี่โจ๊กเอง 🎉 น้อง") == "[ชื่อ]เอง  น้อง"

    text = sheet(COMPARED, rows(), "v1")
    assert not any(tutor in text for tutor in tutors())
    assert [c["id"] for c in sheet_order(CASES, "v1")][:24] != [c["id"] for c in COMPARED]


def test_eval_the_sheet_reads_back_what_was_written():
    empty = sheet(CASES, rows(), "v1")
    assert not any(read_sheet(empty, CASES, "v1").values())

    filled = empty.replace("ทาย: ", "ทาย: 2", 1).replace("ผ่าน: ", "ผ่าน: y", 1)
    read = read_sheet(filled, CASES, "v1")
    first = sheet_order(CASES, "v1")[0]["id"]
    assert {id: fields for id, fields in read.items() if fields} == {
        first: {"ทาย": "2", "ผ่าน": "y"}
    }


def test_eval_passes_when_everything_is_read_and_right():
    result = score(CASES, rows(), all_read())
    assert (result["passed"], result["still_to_read"]) == (True, 0)


def test_eval_an_unread_sheet_does_not_pass_and_names_no_tutor():
    result = score(CASES, rows(), {})
    assert (result["code_passed"], result["passed"], result["still_to_read"]) == (True, False, 30)
    assert "content_ids" not in result


def test_eval_guesses_pass_at_the_limit():
    allowed = round(len(COMPARED) * (1 - GUESS_TARGET))

    def with_wrong(count: int) -> bool:
        read = all_read()
        for case in COMPARED[:count]:
            read[case["id"]]["ทาย"] = "3" if NUMBER[case["tutor"]] != "3" else "1"
        return score(CASES, rows(), read)["passed"]

    assert with_wrong(allowed) is True
    assert with_wrong(allowed + 1) is False


@pytest.mark.parametrize("kind", ["compare", "commands"])
def test_eval_one_reply_read_as_wrong_fails(kind: str):
    read = all_read()
    read[next(c["id"] for c in CASES if c["kind"] == kind)]["ผ่าน"] = "n"
    assert score(CASES, rows(), read)["passed"] is False


def test_eval_one_broken_voice_rule_or_a_failed_call_fails():
    assert score(CASES, rows(first="น้องลองดูครับ"), all_read())["passed"] is False

    failed = rows()
    failed[COMPARED[0]["id"]] = {"shown": "", "error": "timeout"}
    result = score(CASES, failed, all_read())
    assert (result["errors"], result["passed"]) == ([COMPARED[0]["id"]], False)


def test_eval_the_name_alone_is_not_a_pronoun():
    gentle = COMPARED[0]
    result = score(CASES, rows(first=f"{gentle['params']['name']}มาแล้ว"), all_read())
    assert result["pronouns"]["without"] == [gentle["id"]]
    assert result["passed"] is True  # 23 of 24 is above the target
