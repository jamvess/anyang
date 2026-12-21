"""The real POST /sessions/{id}/uploads with a token outside APP_ENV=local
(specs/features/check/storage-image-store.md §2.1 · AC-1 to AC-6, AC-boundary-upload).

No network: Storage is `FakeStorage` (tests/unit/storage_fakes.py) through the
`get_material_storage` dependency, the session comes from the room repository fake of #123.

Interfaces these tests expect (to be built by /implement-feature):
- `/uploads` with a user and not local: body checks first, then the session (404 / 409 / 503 as
  room-sessions-db.md §2.7), then `signed_upload_url(path)` of the `MaterialStorage` that
  `get_material_storage` gives (the user's JWT on bucket `materials`) · no `X-Stub`
- a Storage failure (`StorageUnavailableError`) → `503 db_unavailable`
"""

import re
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.db.exam_preps import DbUnavailableError
from app.main import app
from app.models.room import BYTES_PER_MB
from app.services.dev_uploads import get_local_mode
from app.services.material_storage import get_material_storage
from app.settings import get_settings
from tests.unit import test_room_sessions_api as room_api
from tests.unit.storage_fakes import SIGNED, FakeStorage
from tests.unit.test_room_sessions_api import NOW, USER, FakeRoomRepo, assert_error

client = room_api.client
fake = room_api.fake
repo = room_api.repo
signed_in = room_api.signed_in

LIMIT = get_settings().ai.guards.max_image_mb * BYTES_PER_MB
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


@pytest.fixture
def storage() -> Iterator[FakeStorage]:
    store = FakeStorage()
    app.dependency_overrides[get_material_storage] = lambda: store
    yield store


def ask(
    client: TestClient,
    session_id: uuid.UUID,
    kind: str = "image",
    content_type: str = "image/png",
    size_bytes: int = 1000,
):
    return client.post(
        f"/sessions/{session_id}/uploads",
        json={
            "kind": kind,
            "content_type": content_type,
            "file_name": "answer.png",
            "size_bytes": size_bytes,
        },
    )


def path_of(session_id: uuid.UUID, ext: str) -> re.Pattern[str]:
    return re.compile(rf"{USER.tenant_id}/sessions/{session_id}/{_UUID}\.{ext}")


# --- happy path -------------------------------------------------------------------------------


def test_TM06_a_photo_gets_a_real_signed_url_without_the_stub_header(
    signed_in: TestClient, repo: FakeRoomRepo, storage: FakeStorage
) -> None:
    # AC-1
    session = repo.add_session()

    response = ask(signed_in, session.id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert path_of(session.id, "png").fullmatch(body["path"])
    assert body["upload_url"] == SIGNED.format(path=body["path"])
    assert "X-Stub" not in response.headers
    assert storage.signed == [body["path"]]


def test_TM06_audio_gets_a_real_signed_url_too(
    signed_in: TestClient, repo: FakeRoomRepo, storage: FakeStorage
) -> None:
    # AC-2
    session = repo.add_session()

    response = ask(signed_in, session.id, kind="audio", content_type="audio/webm;codecs=opus")

    assert response.status_code == 200, response.text
    assert path_of(session.id, "webm").fullmatch(response.json()["path"])
    assert "X-Stub" not in response.headers
    assert storage.signed == [response.json()["path"]]


# --- the session ------------------------------------------------------------------------------


def test_TM06_an_unknown_session_is_not_found_and_storage_is_not_asked(
    signed_in: TestClient, storage: FakeStorage
) -> None:
    # AC-3
    assert_error(ask(signed_in, uuid.uuid4()), 404, "not_found")
    assert storage.calls == 0


def test_TM06_an_ended_session_gets_409_and_storage_is_not_asked(
    signed_in: TestClient, repo: FakeRoomRepo, storage: FakeStorage
) -> None:
    # AC-3
    session = repo.add_session(ended_at=NOW)

    assert_error(ask(signed_in, session.id), 409, "session_already_ended")
    assert storage.calls == 0


def test_TM06_the_database_down_gives_503_and_storage_is_not_asked(
    signed_in: TestClient, repo: FakeRoomRepo, storage: FakeStorage, monkeypatch
) -> None:
    # AC-3
    session = repo.add_session()

    def down(session_id):
        raise DbUnavailableError("get session")

    monkeypatch.setattr(repo, "get_session", down)

    assert_error(ask(signed_in, session.id), 503, "db_unavailable")
    assert storage.calls == 0


def test_TM06_storage_down_gives_503_without_its_details(
    signed_in: TestClient, repo: FakeRoomRepo, storage: FakeStorage
) -> None:
    # AC-4
    session = repo.add_session()
    storage.fail_sign = True

    response = ask(signed_in, session.id)

    assert_error(response, 503, "db_unavailable")
    assert "storage" not in response.text.lower()


# --- body checks come first -------------------------------------------------------------------


def test_TM21_an_unsupported_type_is_refused_before_the_session_or_storage(
    signed_in: TestClient, storage: FakeStorage
) -> None:
    # AC-5 · an unknown session: 422, not 404, shows the body is checked first
    assert_error(ask(signed_in, uuid.uuid4(), content_type="image/gif"), 422, "unsupported_type")
    assert storage.calls == 0


@pytest.mark.parametrize(
    ("size", "allowed"),
    [(LIMIT - 1, True), (LIMIT, True), (LIMIT + 1, False)],
    ids=["limit-1", "limit", "limit+1"],
)
def test_TM21_image_size_boundary_at_max_image_mb(
    signed_in: TestClient, repo: FakeRoomRepo, storage: FakeStorage, size: int, allowed: bool
) -> None:
    # AC-boundary-upload
    session = repo.add_session()

    response = ask(signed_in, session.id, size_bytes=size)

    if allowed:
        assert response.status_code == 200, response.text
        assert "X-Stub" not in response.headers
        assert storage.signed == [response.json()["path"]]
    else:
        assert_error(response, 422, "file_too_large")
        assert storage.calls == 0


# --- other paths stay as they are -------------------------------------------------------------


def test_TM06_without_a_token_the_stub_stays(client: TestClient, storage: FakeStorage) -> None:
    # AC-6
    response = ask(client, uuid.uuid4())

    assert response.status_code == 200, response.text
    assert response.headers.get("X-Stub") == "true"
    assert storage.calls == 0


def test_TM06_on_a_local_machine_an_image_gets_the_api_upload_url(
    signed_in: TestClient, repo: FakeRoomRepo, storage: FakeStorage
) -> None:
    # AC-6
    app.dependency_overrides[get_local_mode] = lambda: True
    session = repo.add_session()

    response = ask(signed_in, session.id)

    assert response.status_code == 200, response.text
    assert "/dev/uploads/" in response.json()["upload_url"]
    assert "X-Stub" not in response.headers
    assert storage.calls == 0
