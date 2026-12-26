"""Asking for progress in the middle of a session in the tutor room on the database
(specs/features/tutor/progress-mid-session.md §2 · AC-7 to AC-19 · TM-11, TM-15, TM-02).

No network. The fakes of test_stage_room.py (topics, progress rows with skills, the session's
planner decisions) through the router with a token. The room fixture of test_planner_room.py
opens a session with a pending problem of LIMIT; `no_pending` ends it for the cases without one.
Expected cards come from `_card` on the same rows (the card of the opening · spec §2.2 item 4);
expected texts are the config templates filled in.

Interfaces these tests expect (to be built by /implement-feature):
- `POST /sessions/{id}/messages` with a progress request: `progress_card` → `token` → `done`,
  with the rows user → card → tutor (spec §2.4) and no AI call
- `RoomTextsConfig.progress_summary`, `progress_back_to_problem`, `progress_unavailable`
"""

import logging
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db.exam_preps import DbUnavailableError
from app.domain.bkt import target_difficulty
from app.services.room_problems import _card
from app.settings import get_settings
from tests.unit import test_room_sessions_api as room_api
from tests.unit import test_stage_room as stage_room
from tests.unit.test_planner_room import CFG, DAYS, Latest, exam, level_of, progress
from tests.unit.test_review_due_room import HIGH
from tests.unit.test_room_problems_api import FACTOR, LIMIT, event, names, requests
from tests.unit.test_room_sessions_api import PREP_ID, assert_error, send
from tests.unit.test_stage_room import (
    CAP3,
    NEED,
    StagePlannerRepo,
    answer_right,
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
room = stage_room.room  # test_planner_room's room on test_stage_room's store and planner

ASK = "ขอดูความคืบหน้า"


def texts():
    return get_settings().messages.room


# --- helpers ------------------------------------------------------------------------------------


def two_topics(room: Room, planner: StagePlannerRepo, mode: str = "normal") -> None:
    """LIMIT ★★★ passed in normal, FACTOR ★★ not started; the session's decision in ``mode``."""
    room.problems.topics = [limit_topic(), factor_topic()]
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, HIGH, d_max=CAP3)
    assert level_of(HIGH, 5, CAP3, 3, "normal") == "passed"
    planner.by_session[room.session_id] = Latest(mode, LIMIT.id)
    exam(room.repo, DAYS)


def no_pending(room: Room) -> None:
    room.problems.ended.add(room.problems.problems[-1].id)


def expected_card(room: Room, mode: str = "normal") -> dict[str, Any]:
    rows = room.problems.list_progress(PREP_ID)
    covered = {LIMIT.id: True}  # no skills: covered (stage-room.md §2.2 item 2)
    card, _ = _card(room.problems.topics, rows, DAYS, mode, covered)
    return card.model_dump(mode="json")


def expected_summary(card: dict[str, Any], pending: bool) -> str:
    line = texts().progress_summary.format(
        passed=card["passed"],
        total=card["total"],
        readiness=int(card["readiness"] * 100 + 0.5),
        days=card["days_left"],
    )
    return f"{line} {texts().progress_back_to_problem}" if pending else line


def saved(room: Room) -> list[Any]:
    return room.repo.messages[room.session_id]


def topic_level(card: dict[str, Any], topic_id: uuid.UUID) -> str:
    return next(t["level"] for t in card["topics"] if t["id"] == str(topic_id))


# --- without a pending problem ------------------------------------------------------------------


def test_TM11_TM15_the_card_and_a_short_summary_come_without_the_model(room: Room, planner):
    # AC-7
    two_topics(room, planner)
    no_pending(room)

    events = room.say(ASK)

    assert names(events) == ["progress_card", "token", "done"]
    card = event(events, "progress_card")
    assert card == expected_card(room)
    assert (card["passed"], card["total"], card["days_left"]) == (1, 2, DAYS)
    assert topic_level(card, LIMIT.id) == "passed"
    assert event(events, "token") == {"speaker": "tutor", "text": expected_summary(card, False)}
    assert room.fake.requests == []


def test_TM11_the_message_the_card_and_the_summary_are_saved_in_order(room: Room, planner):
    # AC-8
    two_topics(room, planner)
    no_pending(room)

    events = room.say(ASK)

    user, card_row, tutor = saved(room)
    assert (user.role, user.content, user.input_mode) == ("user", ASK, "text")
    assert (card_row.role, card_row.content, card_row.input_mode) == ("card", None, None)
    assert dict(card_row.card) == event(events, "progress_card")
    assert (tutor.role, tutor.content) == ("tutor", event(events, "token")["text"])
    assert event(events, "done")["message_ids"] == [str(tutor.id)]


@pytest.mark.parametrize(("mode", "passed"), [("tight", True), (None, False)])
def test_TM11_the_card_uses_the_mode_of_the_session(room: Room, planner, mode, passed):
    # AC-9: a ★★ topic at the tight difficulty passes in tight only; no decision → normal
    two_topics(room, planner)
    tight_d = target_difficulty(2, "tight", CFG)
    room.problems.rows[FACTOR.id] = progress(FACTOR.id, HIGH, d_max=tight_d)
    assert level_of(HIGH, 5, tight_d, 2, "tight") == "passed"
    assert level_of(HIGH, 5, tight_d, 2, "normal") != "passed"
    if mode is None:
        del planner.by_session[room.session_id]
    else:
        planner.by_session[room.session_id] = Latest(mode, LIMIT.id)
    no_pending(room)

    events = room.say(ASK)

    assert (topic_level(event(events, "progress_card"), FACTOR.id) == "passed") is passed
    assert planner.recorded == []


@pytest.mark.parametrize(("covered", "passes"), [(NEED - 1, False), (NEED, True)])
def test_TM11_the_card_reads_the_skill_coverage(room: Room, planner, covered, passes):
    # AC-10
    two_topics(room, planner)
    a = skill("A", 1)
    room.problems.skills = {LIMIT.id: [a]}
    room.problems.rows[LIMIT.id] = progress(
        LIMIT.id, HIGH, d_max=CAP3, skill_coverage={a.id: covered}
    )
    no_pending(room)

    events = room.say(ASK)

    assert (topic_level(event(events, "progress_card"), LIMIT.id) == "passed") is passes


def test_TM11_another_message_still_goes_to_the_tutor(room: Room, planner):
    # AC-11
    two_topics(room, planner)
    no_pending(room)

    events = room.say("ไม่เข้าใจข้อนี้")

    assert "progress_card" not in names(events)
    assert len(requests(room.fake, "tutor_reply")) == 1


# --- with a pending problem ---------------------------------------------------------------------


def test_TM11_a_pending_problem_gets_the_card_without_a_check(room: Room, planner):
    # AC-12
    two_topics(room, planner)

    events = room.say("ขอดู progress")

    assert names(events) == ["progress_card", "token", "done"]
    card = event(events, "progress_card")
    assert card == expected_card(room)
    assert event(events, "token")["text"] == expected_summary(card, True)
    assert event(events, "token")["text"].endswith(texts().progress_back_to_problem)
    assert room.fake.requests == []


def test_TM11_the_pending_problem_stays_pending(room: Room, planner):
    # AC-13
    two_topics(room, planner)
    pending = room.problems.problems[-1]

    room.say(ASK)

    assert room.problems.attempts == []
    assert planner.saved_stages == []
    assert room.problems.session_problem(room.session_id) == pending
    assert [m.card for m in saved(room) if m.role == "card" and "problem" in (m.card or {})] == []
    assert event(answer_right(room), "verdict")["verdict"] == "correct"
    assert room.problems.attempts[-1]["problem_id"] == pending.id


def test_TM11_a_pending_problem_saves_the_same_rows(room: Room, planner):
    # AC-14
    two_topics(room, planner)

    events = room.say(ASK)

    assert [m.role for m in saved(room)] == ["user", "card", "tutor"]
    assert saved(room)[0].content == ASK
    assert dict(saved(room)[1].card) == event(events, "progress_card")
    assert event(events, "done")["message_ids"] == [str(saved(room)[2].id)]


# --- edges --------------------------------------------------------------------------------------


def fail(*_args: Any, **_kwargs: Any) -> Any:
    raise DbUnavailableError("down")


@pytest.mark.parametrize("pending", [False, True], ids=["no_problem", "pending"])
@pytest.mark.parametrize("read", ["list_progress", "list_topics", "get_prep"])
def test_TM11_no_card_when_the_progress_cannot_be_read(
    room: Room, planner, monkeypatch, caplog, read, pending
):
    # AC-15
    two_topics(room, planner)
    if not pending:
        no_pending(room)
    target = room.repo if read == "get_prep" else room.problems
    monkeypatch.setattr(target, read, fail)

    with caplog.at_level(logging.WARNING):
        events = room.say(ASK)

    assert names(events) == ["token", "done"]
    assert event(events, "token") == {"speaker": "tutor", "text": texts().progress_unavailable}
    assert [m.role for m in saved(room)] == ["user", "tutor"]
    assert saved(room)[1].content == texts().progress_unavailable
    assert any(r.levelno >= logging.WARNING for r in caplog.records)
    assert room.fake.requests == []


def test_TM11_a_card_that_cannot_be_saved_still_shows(room: Room, planner, caplog):
    # AC-16
    two_topics(room, planner)
    no_pending(room)
    room.repo.fail_insert_role = "card"

    with caplog.at_level(logging.WARNING):
        events = room.say(ASK)

    assert names(events) == ["progress_card", "token", "done"]
    assert [m.role for m in saved(room)] == ["user", "tutor"]
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_TM11_a_session_without_topics_asks_the_tutor(room: Room, planner):
    # AC-17
    room.problems.topics = []
    exam(room.repo, DAYS)
    no_pending(room)

    events = room.say(ASK)

    assert "progress_card" not in names(events)
    assert len(requests(room.fake, "tutor_reply")) == 1


def test_TM11_an_ended_session_is_409(signed_in: TestClient, repo, store, planner):
    # AC-18
    session = repo.add_session(ended_at=room_api.NOW)

    assert_error(send(signed_in, session.id, ASK), 409, "session_already_ended")
    assert repo.messages[session.id] == []


def test_TM11_the_stub_room_does_not_change(client: TestClient):
    # AC-19: without a token the stub answers a progress request like any other message
    session_id = uuid.uuid4()

    asked = parse_sse(send(client, session_id, ASK).text)
    other = parse_sse(send(client, session_id, "อธิบายหน่อย").text)

    assert names(asked) == names(other)
