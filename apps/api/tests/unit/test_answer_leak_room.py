"""The tutor room never shows the answer of the open problem
(specs/features/ai/answer-leak-stream.md §2.5 · AC-15 to AC-18 · AM-13).

The database room of test_room_answers_db.py (open problem `x^2-49`, answer `(x-7)(x+7)`,
`local` for the hint ladder), the opening of test_room_problems_api.py and the demo room of
test_demo_room.py. SymPy of the leak check runs in-process. The fallback is
`config/messages.yaml` → `room.answer_leak_fallback`, never a literal here.
"""

import json
from typing import Any

import pytest

import app.math.answer_leak as leak_module
from app.settings import get_settings
from tests.unit import test_demo_room as demo
from tests.unit import test_room_answers_db as answers
from tests.unit import test_room_problems_api as problems_api
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_answer_leak_sympy import CountingPool
from tests.unit.test_room_answers_db import (
    WRONG,
    Room,
    classify,
    directive_of,
    event,
    local_room,
    names,
    typed,
)
from tests.unit.test_room_problems_api import OPEN, generated, requests, script
from tests.unit.test_tutor_reply_stream_api import parse_sse

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in
room = answers.room
problems = problems_api.problems
local = demo.local
clean_overrides = demo.clean_overrides

ANSWER = "(x-7)(x+7)"
SWAPPED = "(x+7)(x-7)"
LEAKS = [f"ก็คือ ${SWAPPED}$ ไง"] * (get_settings().ai.guards.answer_leak_retries + 1)
NOT_AN_ANSWER = json.dumps({"is_answer": False, "lines": []})
GIVE_UP = json.dumps({"is_answer": False, "lines": [], "give_up": True})


@pytest.fixture(autouse=True)
def pool(monkeypatch: pytest.MonkeyPatch) -> CountingPool:
    counting = CountingPool()
    monkeypatch.setattr(leak_module, "default_pool", lambda: counting)
    return counting


def fallback() -> str:
    return get_settings().messages.room.answer_leak_fallback


def said(events: list[tuple[str, Any]]) -> str:
    return "".join(data["text"] for name, data in events if name == "token")


def saved_tutor(room: Room) -> list[str]:
    return [m.content for m in room.repo.messages[room.session_id] if m.role == "tutor"]


def assert_stopped(events: list[tuple[str, Any]]) -> None:
    text = said(events)
    assert SWAPPED not in text and ANSWER not in text
    assert text.endswith(fallback())
    assert "error" not in names(events)
    assert names(events)[-1] == "done"


# --- tutor_reply ----------------------------------------------------------------------------------


def test_AM13_TM13_a_chat_reply_with_the_answer_is_stopped_and_saved_as_shown(room: Room):
    # AC-15
    room.script(typed_answer=[NOT_AN_ANSWER], tutor_reply=LEAKS)

    events = room.say("ข้อนี้ตอบอะไร")

    assert_stopped(events)
    assert saved_tutor(room)[-1] == said(events)
    assert len(room.requests("tutor_reply")) == len(LEAKS)
    assert room.open.id not in room.problems.ended
    assert room.problems.attempts == []


def test_AM13_without_an_open_problem_a_reply_may_have_any_math(room: Room):
    # AC-18
    room.problems.ended.add(room.open.id)
    room.script(tutor_reply=[f"ก็คือ ${SWAPPED}$ ไง"])

    events = room.say("แยกตัวประกอบ x^2-49 ให้ดูหน่อย")

    assert said(events) == f"ก็คือ ${SWAPPED}$ ไง"
    assert len(room.requests("tutor_reply")) == 1


# --- explain_check --------------------------------------------------------------------------------

STILL_OPEN = [
    pytest.param(["x^2-49", "= (x^2-49)"], classify("incomplete", "concept"), 0, "continue"),
    pytest.param(WRONG, classify("incorrect", "sign", 2), 0, "hint_1"),
    pytest.param(WRONG, classify("incorrect", "sign", 2), 1, "hint_2"),
    pytest.param([ANSWER], classify("correct"), 0, "ask_working"),
]


@local_room
@pytest.mark.parametrize(("lines", "verdict", "earlier", "directive"), STILL_OPEN)
def test_AM13_an_explanation_of_an_open_problem_never_shows_the_answer(
    room: Room, lines, verdict, earlier, directive
):
    # AC-16
    room.script(
        typed_answer=[typed(lines)] * (earlier + 1),
        check_answer=[verdict] * (earlier + 1),
        explain_check=["ใบ้"] * earlier + LEAKS,
    )
    for _ in range(earlier):
        room.say("คำตอบ")

    events = room.say("คำตอบ")

    assert directive_of(room.requests("explain_check")[-1]) == directive
    assert_stopped(events)
    assert event(events, "problem")["problem_id"] == str(room.open.id)
    assert said(events) in saved_tutor(room)


@local_room
def test_AM13_the_line_of_the_student_may_be_quoted_in_a_hint(room: Room):
    # AC-14, AC-16: the answer was there on the way, then the last line went wrong
    lines = ["x^2-49", "= (x-7)(x+7)", "= (x-7)(x-7)"]
    quote = f"บรรทัด 2 ${ANSWER}$ แล้วบรรทัด 3 ล่ะ"
    room.script(
        typed_answer=[typed(lines)],
        check_answer=[classify("incorrect", "sign", 3)],
        explain_check=[quote],
    )

    assert said(room.say("คำตอบ")) == quote


@pytest.mark.parametrize(
    ("typed_answer", "check", "directive"),
    [
        (typed(["x^2-49", "= (x-7)(x+7)"]), [classify("correct")], "praise_and_show"),
        (typed(WRONG), [classify("incorrect", "sign", 2)], "reveal"),
        (GIVE_UP, [], "reveal"),
    ],
    ids=["right", "wrong", "gives up"],
)
def test_AM13_the_solution_of_a_finished_problem_is_shown(
    room: Room, typed_answer, check, directive
):
    # AC-16
    solution = f"วิธีทำ $$x^2-49 = {SWAPPED}$$"
    room.script(
        typed_answer=[typed_answer],
        check_answer=check,
        explain_check=[solution],
        generate_problem=[generated()],
    )

    events = room.say("คำตอบ")

    assert directive_of(room.requests("explain_check")[0]) == directive
    assert said(events).startswith(solution)


# --- open_session ---------------------------------------------------------------------------------


def test_AM13_TM15_a_greeting_with_the_answer_is_stopped_and_the_problem_follows(
    signed_in, problems, fake
):
    # AC-17 · the answer of `generated()` is 4
    leaks = ["ข้อแรกตอบ $4$ นะ"] * len(LEAKS)
    script(fake, generate_problem=[generated()], open_session=leaks)

    events = parse_sse(signed_in.post(OPEN).text)

    assert "$4$" not in said(events)
    assert said(events).endswith(fallback())
    assert names(events)[-2:] == ["problem", "done"]
    assert len(requests(fake, "open_session")) == len(leaks)


def test_AM13_a_greeting_without_a_problem_is_not_checked(signed_in, problems, fake):
    # AC-18: no verified problem after every try
    tries = get_settings().learning.checker.max_generate_retries + 1
    script(
        fake,
        generate_problem=[RuntimeError("down")] * tries,
        open_session=["วันนี้ลอง $4$ หัวข้อ"],
    )

    events = parse_sse(signed_in.post(OPEN).text)

    assert said(events).startswith("วันนี้ลอง $4$ หัวข้อ")
    assert "problem" not in names(events)


# --- the demo room on a local machine -------------------------------------------------------------


def test_AM13_the_demo_room_stops_a_greeting_and_a_reply_with_the_answer(client, local):
    # AC-15, AC-17
    fake, _ = local({"open_session": LEAKS, "typed_answer": [NOT_AN_ANSWER], "tutor_reply": LEAKS})

    opening = parse_sse(client.post(demo.OPEN_ROOM).text)
    chat = demo.say(client, "ข้อนี้ตอบอะไร")

    assert_stopped(opening)
    assert demo.event(opening, "problem")["problem_id"] == demo.P1.problem_id
    assert_stopped(chat)
    seen = demo.conversation_of(demo.requests_for(fake, "tutor_reply")[0])
    assert SWAPPED not in seen  # what is remembered is what was shown
