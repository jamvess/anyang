"""Photos and canvas in the room with a token outside APP_ENV=local, read from Storage
(specs/features/check/storage-image-store.md §2.2, §2.4 · AC-7 to AC-13 at the router).

No network: Storage is `FakeStorage` through `get_material_storage`, so the real
`get_image_store` picks `SupabaseImageStore` (not local, a user). The room and problem
repositories are the fakes of room-answers-db (#132); SymPy is real; APP_ENV is not local.

Interfaces these tests expect (to be built by /implement-feature):
- the photo and confirm paths use `DbRoomState` in every env when there is a token and an
  `ImageStore` (room-answers-db.md §2.1 items 2-3 as changed by this spec)
- `ImageTooLargeError` → `422 file_too_large`, `NotAnImageError` → `422 unsupported_type`,
  `StorageUnavailableError` → `503 db_unavailable`, all before the SSE starts
"""

import json
import uuid
from collections.abc import Iterator

import pytest

from app.db.errors import DbUnavailableError
from app.main import app
from app.models.room import BYTES_PER_MB
from app.services.material_storage import get_material_storage
from app.settings import get_settings
from tests.unit import test_room_answers_db as answers
from tests.unit.storage_fakes import FakeStorage
from tests.unit.test_room_answers_db import (
    NEXT,
    RIGHT,
    WRONG,
    Room,
    classify,
    directive_of,
    event,
    names,
)
from tests.unit.test_room_problems_api import generated
from tests.unit.test_room_sessions_api import USER, assert_error
from tests.unit.test_tutor_reply_stream_api import parse_sse

client = answers.client
fake = answers.fake
no_retry_sleep = answers.no_retry_sleep
repo = answers.repo
signed_in = answers.signed_in
room = answers.room  # not local unless parametrized

LIMIT = get_settings().ai.guards.max_image_mb * BYTES_PER_MB
PNG = b"\x89PNG canvas strokes"


@pytest.fixture
def storage() -> Iterator[FakeStorage]:
    store = FakeStorage()
    app.dependency_overrides[get_material_storage] = lambda: store
    yield store


def upload(room: Room, storage: FakeStorage, size: int | None = None) -> str:
    """Ask /uploads for a path, then put the object there like the browser's PUT."""
    ticket = room.client.post(
        f"/sessions/{room.session_id}/uploads",
        json={
            "kind": "image",
            "content_type": "image/png",
            "file_name": "canvas.png",
            "size_bytes": len(PNG),
        },
    )
    assert ticket.status_code == 200, ticket.text
    path = ticket.json()["path"]
    storage.put(path, PNG, "image/png", size=size)
    return path


def send_photo(room: Room, path: str):
    return room.client.post(f"/sessions/{room.session_id}/messages", json={"image_path": path})


def confirm(room: Room, lines: list[str]):
    return room.client.post(f"/sessions/{room.session_id}/ocr/confirm", json={"lines": lines})


def preview_of(lines: list[str]) -> str:
    return json.dumps({"lines": [{"latex": x, "confidence": 0.9} for x in lines], "notes": ""})


def saved(room: Room) -> list[tuple[str, str]]:
    return [(m.role, m.content) for m in room.repo.messages.get(room.session_id, [])]


# --- happy path -------------------------------------------------------------------------------


def test_AM01_TM06_a_canvas_answer_is_read_from_storage_on_the_database_room(
    room: Room, storage: FakeStorage
) -> None:
    # AC-7
    room.script(extract_answer=[preview_of(RIGHT)])
    path = upload(room, storage)

    events = parse_sse(send_photo(room, path).text)

    assert "ocr_preview" in names(events)
    assert storage.infos == [path]
    assert storage.downloads == [path]
    images = room.requests("extract_answer")[0].images
    assert [(i.data, i.mime_type) for i in images] == [(PNG, "image/png")]
    assert room.open.text in room.requests("extract_answer")[0].prompt  # the DB's open problem
    assert any(r == "system" and c.startswith("(ส่งรูปวิธีทำ)") for r, c in saved(room))


def test_AM02_AM07_confirming_outside_local_checks_saves_and_reveals_on_a_wrong_answer(
    room: Room, storage: FakeStorage
) -> None:
    # AC-8 · no hint ladder outside local: the first wrong answer gets the solution
    room.script(
        extract_answer=[preview_of(WRONG)],
        check_answer=[classify("incorrect", "sign", 2)],
        explain_check=["ดูบรรทัดสอง"],
        generate_problem=[generated()],
    )
    path = upload(room, storage)
    parse_sse(send_photo(room, path).text)

    events = parse_sse(confirm(room, WRONG).text)

    order = names(events)
    assert order.index("verdict") < order.index("token")
    assert event(events, "verdict")["verdict"] == "incorrect"
    assert len(room.problems.attempts) == 1
    assert room.problems.attempts[0]["problem_id"] == room.open.id
    assert directive_of(room.requests("explain_check")[0]) == "reveal"
    assert ("token", {"speaker": "tutor", "text": NEXT}) in events
    assert "problem" in order
    assert any(r == "system" and c.startswith("(ยืนยันคำตอบ)") for r, c in saved(room))


# --- paths that never reach Storage -----------------------------------------------------------


@pytest.mark.parametrize(
    "whose",
    ["other-session", "other-tenant", "dot-dot"],
)
def test_SA06_a_path_outside_this_session_is_not_found_and_storage_is_not_asked(
    room: Room, storage: FakeStorage, whose: str
) -> None:
    # AC-9
    tenant, session = USER.tenant_id, room.session_id
    path = {
        "other-session": f"{tenant}/sessions/{uuid.uuid4()}/{uuid.uuid4()}.png",
        "other-tenant": f"{uuid.uuid4()}/sessions/{session}/{uuid.uuid4()}.png",
        "dot-dot": f"{tenant}/sessions/{session}/../{uuid.uuid4()}.png",
    }[whose]
    storage.put(path, PNG, "image/png")

    assert_error(send_photo(room, path), 404, "not_found")
    assert storage.calls == 0
    assert room.requests("extract_answer") == []


def test_AM01_no_object_at_the_path_is_not_found_and_no_ai_runs(
    room: Room, storage: FakeStorage
) -> None:
    # AC-10
    path = f"{USER.tenant_id}/sessions/{room.session_id}/{uuid.uuid4()}.png"

    assert_error(send_photo(room, path), 404, "not_found")
    assert storage.downloads == []
    assert room.requests("extract_answer") == []


def test_TM21_an_object_that_is_not_an_image_is_unsupported(
    room: Room, storage: FakeStorage
) -> None:
    # AC-11 · spec §10 item 1 (Junior 2026-12-08): 422 unsupported_type, nothing downloaded
    path = f"{USER.tenant_id}/sessions/{room.session_id}/{uuid.uuid4()}.png"
    storage.put(path, b"OggS", "audio/webm")

    assert_error(send_photo(room, path), 422, "unsupported_type")
    assert storage.downloads == []
    assert room.requests("extract_answer") == []


@pytest.mark.parametrize(
    ("size", "allowed"),
    [(LIMIT - 1, True), (LIMIT, True), (LIMIT + 1, False)],
    ids=["limit-1", "limit", "limit+1"],
)
def test_TM21_a_photo_over_max_image_mb_by_its_metadata_is_refused_without_download(
    room: Room, storage: FakeStorage, size: int, allowed: bool
) -> None:
    # AC-boundary-read at the router
    room.script(extract_answer=[preview_of(RIGHT)])
    path = upload(room, storage, size=size)

    response = send_photo(room, path)

    if allowed:
        assert "ocr_preview" in names(parse_sse(response.text))
        assert storage.downloads == [path]
    else:
        assert_error(response, 422, "file_too_large")
        assert storage.downloads == []
        assert room.requests("extract_answer") == []


@pytest.mark.parametrize("where", ["metadata", "download"])
def test_TM06_storage_down_gives_503_before_the_stream_and_saves_nothing(
    room: Room, storage: FakeStorage, where: str
) -> None:
    # AC-12
    path = upload(room, storage)
    before = len(saved(room))
    storage.fail_info = where == "metadata"
    storage.fail_download = where == "download"

    assert_error(send_photo(room, path), 503, "db_unavailable")
    assert room.requests("extract_answer") == []
    assert len(saved(room)) == before


def test_TM06_without_a_token_a_photo_keeps_the_stub(client, storage: FakeStorage) -> None:
    # AC-13 · no user → no store → the stub image_reply of photo-check-in-room
    response = client.post(
        f"/sessions/{uuid.uuid4()}/messages",
        json={"image_path": f"{uuid.uuid4()}/sessions/{uuid.uuid4()}/a.png"},
    )

    assert response.status_code == 200, response.text
    assert response.headers.get("X-Stub") == "true"
    assert storage.calls == 0


# --- added after /code-review of #198 (Junior 2026-12-08) -------------------------------------


def _db_down(*args, **kwargs):
    raise DbUnavailableError("session problem")


def test_TM06_the_open_problem_unreadable_gives_503_before_the_photo_stream(
    room: Room, storage: FakeStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    # AC-16 · not "no problem to answer" (spec §2.4 item 4)
    path = upload(room, storage)
    monkeypatch.setattr(room.problems, "session_problem", _db_down)

    assert_error(send_photo(room, path), 503, "db_unavailable")
    assert room.requests("extract_answer") == []


def test_TM06_the_open_problem_unreadable_gives_503_before_the_confirm_stream(
    room: Room, storage: FakeStorage, monkeypatch: pytest.MonkeyPatch
) -> None:
    # AC-16
    room.script(extract_answer=[preview_of(RIGHT)])
    path = upload(room, storage)
    parse_sse(send_photo(room, path).text)
    monkeypatch.setattr(room.problems, "session_problem", _db_down)

    assert_error(confirm(room, RIGHT), 503, "db_unavailable")
    assert room.requests("check_answer") == []
