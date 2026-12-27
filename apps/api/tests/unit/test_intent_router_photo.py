"""Photos and confirmed handwriting skip the intent router
(specs/features/tutor/intent-router.md §2.1 item 2 · AC-13 · ai-orchestration §2.2.5).

The database room of test_room_answers_db.py with the storage fakes of
test_storage_photo_room.py. No `route_intent` script: a call would show in the fake's requests.
"""

from tests.unit import test_room_answers_db as answers
from tests.unit import test_storage_photo_room as photo
from tests.unit.storage_fakes import FakeStorage
from tests.unit.test_room_answers_db import RIGHT, Room, classify, event, names
from tests.unit.test_room_problems_api import generated
from tests.unit.test_tutor_reply_stream_api import parse_sse

client = answers.client
fake = answers.fake
no_retry_sleep = answers.no_retry_sleep
repo = answers.repo
signed_in = answers.signed_in
room = answers.room
storage = photo.storage


def test_SA09_a_photo_and_its_confirm_do_not_ask_route_intent(
    room: Room, storage: FakeStorage
) -> None:
    # AC-13
    room.script(
        extract_answer=[photo.preview_of(RIGHT)],
        check_answer=[classify("correct")],
        explain_check=["เก่งมาก"],
        generate_problem=[generated()],
    )
    path = photo.upload(room, storage)

    sent = parse_sse(photo.send_photo(room, path).text)
    confirmed = parse_sse(photo.confirm(room, RIGHT).text)

    assert "ocr_preview" in names(sent)
    assert event(confirmed, "verdict")["verdict"] == "correct"
    assert room.requests("route_intent") == []
