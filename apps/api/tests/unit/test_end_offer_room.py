"""The tutor offers to end the session, in the room on the database
(specs/features/tutor/session-end-offer.md §2 · AC-8 to AC-20 · TM-12).

No network. The fakes of test_stage_room.py through the router with a token, and the buddy of
test_buddy_room.py. The clock is NOW (12:00 in Bangkok); `studied` puts the start of the session
and its messages in the past, so the time studied today is known. The open problem is LIMIT's
`(x-7)(x+7)`.

Interfaces these tests expect (to be built by /implement-feature):
- the offer is one `token` of the tutor before "ข้อต่อไปนะ", between blank lines, and one saved
  `tutor` message with the text of the config as it is (spec §2.6)
"""

import logging
import uuid
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from app.db.exam_preps import DbUnavailableError
from app.domain.bkt import target_difficulty, update_mastery
from app.main import app
from app.services.dev_uploads import get_local_mode, get_local_upload_dir
from app.settings import get_settings
from tests.unit import test_buddy_room as buddy_room
from tests.unit import test_room_sessions_api as room_api
from tests.unit import test_stage_room as stage_room
from tests.unit.test_buddy_room import BUDDY_LINE, TUTOR_LINE, done_answer, scene, with_trap
from tests.unit.test_planner_room import CFG, DAYS, Latest, exam, level_of, progress, topic
from tests.unit.test_review_due_room import HIGH
from tests.unit.test_room_answers_db import (
    JPEG,
    NEXT,
    RIGHT,
    classify,
    factor_problem,
    typed,
)
from tests.unit.test_room_problems_api import LIMIT, event, generated, names
from tests.unit.test_room_sessions_api import NOW, USER
from tests.unit.test_stage_room import (
    GIVE_UP,
    StagePlannerRepo,
    answer_right,
    answer_wrong,
    factor_topic,
    limit_topic,
    skill,
)
from tests.unit.test_topic_progress_db import Room
from tests.unit.test_tutor_reply_stream_api import parse_sse

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in
store = stage_room.store
planner = stage_room.planner
room = stage_room.room
buddy = buddy_room.buddy

DAILY = 30  # what the user set (S08); not a threshold of the learning model
SESSION = CFG.planner.default_session_minutes
STEP = CFG.session.idle_minutes_to_end / 2  # a gap that counts
NEARLY = 0.9  # one more right answer passes LIMIT


# --- helpers ------------------------------------------------------------------------------------


def text_of(reason: str) -> str:
    return getattr(get_settings().messages.room, f"end_offer_{reason}")


def saved(room: Room) -> list[Any]:
    return room.repo.messages[room.session_id]


def offers(room: Room) -> list[str]:
    """The reasons of the saved offers, in order."""
    reasons = {text_of(r): r for r in ("goal", "time", "ready")}
    return [reasons[m.content] for m in saved(room) if m.role == "tutor" and m.content in reasons]


def tutor_text(events: list[tuple[str, Any]]) -> str:
    return "".join(d["text"] for n, d in events if n == "token" and d["speaker"] == "tutor")


def studied(room: Room, minutes: float) -> None:
    """The session started ``minutes`` ago, with a message at least every STEP since."""
    start = NOW - timedelta(minutes=minutes)
    room.repo.sessions[room.session_id] = replace(
        room.repo.sessions[room.session_id], started_at=start
    )
    at = 0.0
    while at < minutes:
        said(room, "system", "(บันทึก)", minutes - at)
        at += STEP


def said(room: Room, role: str, text: str, minutes_ago: float) -> None:
    record = room.repo.add_message(
        tenant_id=USER.tenant_id,
        session_id=room.session_id,
        role=role,
        content=text,
        input_mode=None,
    )
    saved(room)[-1] = replace(record, created_at=NOW - timedelta(minutes=minutes_ago))


def in_limit(room: Room, planner: StagePlannerRepo, daily: float | None = DAILY) -> None:
    """The session works on LIMIT ★★★ (not started); FACTOR comes after it."""
    room.problems.topics = [limit_topic(), factor_topic()]
    planner.by_session[room.session_id] = Latest("normal", LIMIT.id)
    exam(room.repo, DAYS, daily)


def nearly_passed(room: Room) -> None:
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, NEARLY)
    after = update_mastery(NEARLY, True, CFG.bkt)
    assert level_of(after, 6, 3, 3, "normal") == "passed"


def another_problem(room: Room) -> None:
    """A new open problem of LIMIT that the same scripted answers fit, in place of the others:
    the scripted next problem would be a repeat of the last one."""
    room.problems.problems[:] = [factor_problem(room.session_id)]


def fail(*_args: Any, **_kwargs: Any) -> Any:
    raise DbUnavailableError("down")


# --- the time is up -----------------------------------------------------------------------------


def test_TM12_after_the_problem_the_tutor_offers_to_end_and_goes_on(room: Room, planner):
    # AC-8
    in_limit(room, planner)
    studied(room, DAILY)

    events = answer_right(room)

    order = names(events)
    assert order[0] == "verdict" and order[-2:] == ["problem", "done"]
    assert tutor_text(events) == f"เก่งมาก\n\n{text_of('time')}\n\n{NEXT}"
    assert offers(room) == ["time"]
    contents = [m.content for m in saved(room)]
    at = contents.index(text_of("time"))
    assert (contents[at - 1], contents[at + 1]) == ("เก่งมาก", NEXT)
    assert room.repo.sessions[room.session_id].ended_at is None


@pytest.mark.parametrize(
    ("daily", "limit"), [(DAILY, DAILY), (None, SESSION)], ids=["set by the user", "default"]
)
def test_TM12_the_minutes_of_the_prep_or_the_default(room: Room, planner, daily, limit):
    # AC-9 (the exact boundary is in test_end_offer.py; the answer itself takes some seconds)
    in_limit(room, planner, daily)
    studied(room, limit - 2)
    answer_right(room)
    assert offers(room) == []

    another_problem(room)
    studied(room, limit)
    answer_right(room)
    assert offers(room) == ["time"]


def test_TM12_a_session_left_open_since_yesterday_is_not_time_up(room: Room, planner):
    # §2.3 item 2
    in_limit(room, planner)
    session = room.repo.sessions[room.session_id]
    room.repo.sessions[room.session_id] = replace(session, started_at=NOW - timedelta(days=1))
    said(room, "tutor", "สวัสดี", 24 * 60)

    answer_right(room)

    assert offers(room) == []


def test_TM12_no_offer_while_the_problem_is_still_open(room: Room, planner):
    # AC-10: the answer without its working keeps the problem open
    in_limit(room, planner)
    studied(room, DAILY)
    room.script(
        typed_answer=[typed(["(x-7)(x+7)"])],
        check_answer=[classify("correct")],
        explain_check=["เขียนวิธีด้วยนะ"],
    )

    room.say("(x-7)(x+7)")
    assert offers(room) == []

    answer_right(room)
    assert offers(room) == ["time"]


# --- the goal and ready -------------------------------------------------------------------------


def test_TM12_a_topic_passed_by_this_answer_is_the_goal(room: Room, planner):
    # AC-11
    in_limit(room, planner)
    nearly_passed(room)

    events = answer_right(room)

    assert offers(room) == ["goal"]
    assert names(events)[-2:] == ["problem", "done"]


@pytest.mark.parametrize("answer", [answer_right, answer_wrong], ids=["right", "wrong"])
def test_TM12_a_review_of_a_passed_topic_is_not_the_goal(room: Room, planner, answer):
    # AC-11
    in_limit(room, planner)
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, HIGH, level="passed")
    room.problems.problems[-1] = replace(room.problems.problems[-1], purpose="review")

    answer(room)

    assert offers(room) == []


def test_TM12_every_topic_passed_is_ready_and_a_review_still_comes(room: Room, planner):
    # AC-12
    in_limit(room, planner)
    room.problems.topics = [limit_topic()]
    nearly_passed(room)

    events = answer_right(room)

    assert offers(room) == ["ready"]
    assert names(events)[-2:] == ["problem", "done"]


def test_TM12_a_topic_not_on_the_exam_does_not_hold_ready_back(room: Room, planner):
    # §2.2: the planner never gives a problem of a 0-importance topic, so it can never pass
    in_limit(room, planner)
    room.problems.topics = [limit_topic(), topic("ประวัติ", 2, 0)]
    nearly_passed(room)

    answer_right(room)

    assert offers(room) == ["ready"]


# --- never forced, never nagging ----------------------------------------------------------------


def test_TM12_the_student_goes_on_after_the_offer_and_is_not_asked_again(room: Room, planner):
    # AC-13 · AC-14: each request reads the offers from the database
    in_limit(room, planner)
    studied(room, DAILY)
    answer_right(room)
    another_problem(room)

    events = answer_right(room)

    assert event(events, "verdict")["verdict"] == "correct"
    assert names(events)[-2:] == ["problem", "done"]
    assert offers(room) == ["time"]


def test_TM12_a_stronger_reason_is_offered_after_a_weaker_one(room: Room, planner):
    # §2.4 item 1
    in_limit(room, planner)
    room.problems.topics = [limit_topic()]
    nearly_passed(room)
    studied(room, DAILY)
    said(room, "tutor", text_of("time"), 1)

    answer_right(room)

    assert offers(room) == ["time", "ready"]


def test_TM12_the_words_of_an_offer_said_by_the_student_are_not_an_offer(room: Room, planner):
    # §2.4 item 2: only the tutor's rows
    in_limit(room, planner)
    studied(room, DAILY)
    said(room, "user", text_of("time"), 1)

    answer_right(room)

    assert offers(room) == ["time"]


def test_TM12_an_offer_of_yesterday_does_not_count(room: Room, planner):
    # §2.4 item 2
    in_limit(room, planner)
    said(room, "tutor", text_of("time"), 24 * 60)
    studied(room, DAILY)

    answer_right(room)

    assert offers(room) == ["time", "time"]


# --- the order of the turn ----------------------------------------------------------------------


def after_buddy(events: list[tuple[str, Any]]) -> list[tuple[str, str]]:
    tokens = [(d["speaker"], d["text"]) for n, d in events if n == "token"]
    return tokens[tokens.index(("buddy", BUDDY_LINE)) + 1 :]


def test_TM12_the_offer_after_the_buddy_starts_a_new_bubble(room: Room, planner, buddy):
    # AC-15: the buddy speaks last (it explains back the topic just passed)
    events = done_answer(room, planner, skill("A", 1), skill("Z", 0))

    rest = after_buddy(events)
    assert "".join(text for _, text in rest) == f"{text_of('goal')}\n\n{NEXT}"
    assert {speaker for speaker, _ in rest} == {"tutor"}
    assert names(events)[-2:] == ["problem", "done"]


def test_TM12_the_offer_after_the_tutors_line_to_the_buddy(room: Room, planner, buddy):
    # AC-15: the tutor answers the buddy, so a blank line comes before the offer
    with_trap(room, planner, buddy)
    exam(room.repo, DAYS, DAILY)
    studied(room, DAILY)
    room.script(buddy_scene=[scene()])

    events = answer_wrong(room)

    said_last = "".join(text for _, text in after_buddy(events))
    assert said_last == f"{TUTOR_LINE}\n\n{text_of('time')}\n\n{NEXT}"


def test_TM12_without_a_next_problem_the_offer_ends_the_turn(room: Room, planner):
    # AC-16
    in_limit(room, planner)
    studied(room, DAILY)
    room.script(**stage_room.RIGHT_ROUND, generate_problem=[RuntimeError("down")] * 9)

    events = room.say("x^2-49 = (x-7)(x+7)")

    assert "problem" not in names(events) and names(events)[-1] == "done"
    assert tutor_text(events) == f"เก่งมาก\n\n{text_of('time')}"
    assert offers(room) == ["time"]


def test_TM12_giving_up_ends_the_problem_so_it_can_offer(room: Room, planner):
    # AC-17
    in_limit(room, planner)
    studied(room, DAILY)
    room.script(typed_answer=[GIVE_UP], explain_check=["เฉลยคือ"], generate_problem=[generated()])

    room.say("ขอดูเฉลย")

    assert offers(room) == ["time"]


def preview_photo(room: Room, tmp_path) -> None:
    app.dependency_overrides[get_local_mode] = lambda: True  # the upload folder is local only
    app.dependency_overrides[get_local_upload_dir] = lambda: tmp_path
    lines = ", ".join(f'{{"latex": "{x}", "confidence": 0.9}}' for x in RIGHT)
    room.script(extract_answer=[f'{{"lines": [{lines}], "notes": ""}}'])
    ticket = room.client.post(
        f"/sessions/{room.session_id}/uploads",
        json={
            "kind": "image",
            "content_type": "image/jpeg",
            "file_name": "a.jpg",
            "size_bytes": len(JPEG),
        },
    ).json()
    room.client.put(ticket["upload_url"], content=JPEG, headers={"Content-Type": "image/jpeg"})
    room.client.post(f"/sessions/{room.session_id}/messages", json={"image_path": ticket["path"]})
    app.dependency_overrides[get_local_mode] = lambda: False


def confirm(room: Room) -> list[tuple[str, Any]]:
    room.script(
        check_answer=[classify("correct")],
        explain_check=["เก่งมาก"],
        generate_problem=[generated()],
    )
    path = f"/sessions/{room.session_id}/ocr/confirm"
    return parse_sse(room.client.post(path, json={"lines": RIGHT}).text)


def test_TM12_a_photo_answer_gets_the_offer_too(room: Room, planner, tmp_path):
    # AC-17
    in_limit(room, planner)
    studied(room, DAILY)
    preview_photo(room, tmp_path)

    events = confirm(room)

    assert offers(room) == ["time"]
    assert names(events)[-2:] == ["problem", "done"]


def test_TM12_a_stale_photo_gets_no_offer(room: Room, planner, tmp_path):
    # AC-20: its problem has ended another way
    in_limit(room, planner)
    studied(room, DAILY)
    preview_photo(room, tmp_path)
    room.problems.ended.add(room.problems.problems[-1].id)
    another_problem(room)

    events = confirm(room)

    assert event(events, "verdict")["verdict"] == "correct"
    assert offers(room) == []


# --- failures and cost --------------------------------------------------------------------------


@pytest.mark.parametrize("read", ["get_prep", "list_topics", "list_progress", "list_messages"])
def test_TM12_no_offer_when_the_facts_cannot_be_read(
    room: Room, planner, monkeypatch, caplog, read: str
):
    # AC-18: the read fails once the tutor explains, so the check itself is not touched
    in_limit(room, planner)
    studied(room, DAILY)
    target = room.repo if read in ("get_prep", "list_messages") else room.problems
    add = room.repo.add_message

    def add_then_fail(**fields: Any) -> Any:
        if fields["content"] == "เก่งมาก":
            monkeypatch.setattr(target, read, fail)
        return add(**fields)

    monkeypatch.setattr(room.repo, "add_message", add_then_fail)

    with caplog.at_level(logging.WARNING):
        events = answer_right(room)

    assert names(events)[-1] == "done"
    assert offers(room) == []
    assert text_of("time") not in tutor_text(events)
    assert any(r.levelno >= logging.WARNING for r in caplog.records)
    if read == "list_messages":  # the next problem does not need it
        assert "problem" in names(events)


def test_TM12_an_offer_that_cannot_be_saved_is_still_sent(room: Room, planner, monkeypatch, caplog):
    # AC-18
    in_limit(room, planner)
    studied(room, DAILY)
    add = room.repo.add_message

    def refuse_offer(**fields: Any) -> Any:
        return fail() if fields["content"] == text_of("time") else add(**fields)

    monkeypatch.setattr(room.repo, "add_message", refuse_offer)

    with caplog.at_level(logging.WARNING):
        events = answer_right(room)

    assert text_of("time") in tutor_text(events)
    assert names(events)[-2:] == ["problem", "done"]
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_TM12_the_offer_costs_no_model_call(room: Room, planner):
    # AC-19: the same answer without and with an offer
    in_limit(room, planner)
    answer_right(room)
    without = [r.purpose for r in room.fake.requests]
    assert offers(room) == []
    room.fake.requests.clear()
    another_problem(room)
    studied(room, DAILY)

    answer_right(room)

    assert offers(room) == ["time"]
    assert [r.purpose for r in room.fake.requests] == without


def test_TM12_an_offer_id_is_not_in_done(room: Room, planner):
    # §2.6 item 3
    in_limit(room, planner)
    studied(room, DAILY)

    events = answer_right(room)

    [row] = [m for m in saved(room) if m.content == text_of("time")]
    assert isinstance(row.id, uuid.UUID)
    assert str(row.id) not in event(events, "done").get("message_ids", [])


# --- added by the self-review of PR #216 --------------------------------------------------------


def test_TM12_a_wrong_answer_is_never_the_goal(room: Room, planner):
    # The session opened tight, whose target is lower: the level turns to passed by the mode,
    # with a wrong answer (§2.2 `goal`).
    tight = target_difficulty(2, "tight", CFG)
    in_limit(room, planner)
    room.problems.topics = [limit_topic(2), factor_topic()]
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, HIGH, d_max=tight)
    planner.by_session[room.session_id] = Latest("tight", LIMIT.id)
    assert level_of(HIGH, 5, tight, 2, "normal") != "passed"

    answer_wrong(room)

    assert room.problems.rows[LIMIT.id]["level"] == "passed"
    assert offers(room) == []


def test_TM12_a_topic_whose_progress_was_not_saved_is_not_the_goal(
    room: Room, planner, monkeypatch
):
    # §2.2 `goal`: the card would still show the topic as not passed
    in_limit(room, planner)
    nearly_passed(room)
    monkeypatch.setattr(room.problems, "save_topic_progress", fail)  # the reads still work

    answer_right(room)

    assert offers(room) == []
