"""`SupabaseImageStore` and `get_image_store`
(specs/features/check/storage-image-store.md §2.2, §2.3 · AC-10, AC-11, AC-boundary-read,
AC-12, AC-13).

No network: the store talks to `FakeStorage` (tests/unit/storage_fakes.py).

Interfaces these tests expect (to be built by /implement-feature):
- `app.services.storage_image_store.SupabaseImageStore(storage)` with
  `async read(path) -> Image | None`; `storage` has `object_info(path)` and `download(path)`
  (`SupabaseMaterialStorage` gains `download`)
- `app.services.storage_image_store.ImageTooLargeError`, raised when the metadata is over
  `guards.max_image_mb` (nothing is downloaded)
- `app.services.storage_image_store.NotAnImageError`, raised when the stored type is not an
  accepted image (nothing is downloaded · spec §10 item 1: 422 unsupported_type)
- a Storage failure raises `app.services.material_storage.StorageUnavailableError`
- `get_image_store(local, upload_dir, storage)`: local → `LocalImageStore`, a storage →
  `SupabaseImageStore`, none → None
"""

import asyncio
import uuid
from pathlib import Path

import pytest

from app.ai.gateway import Image
from app.models.room import BYTES_PER_MB
from app.services.dev_uploads import LocalImageStore
from app.services.material_storage import StorageUnavailableError, SupabaseMaterialStorage
from app.services.photo_check import get_image_store
from app.services.storage_image_store import (
    ImageTooLargeError,
    NotAnImageError,
    SupabaseImageStore,
)
from app.settings import get_settings
from tests.unit.storage_fakes import FakeStorage

LIMIT = get_settings().ai.guards.max_image_mb * BYTES_PER_MB
PNG = b"\x89PNG handwriting"
PATH = f"{uuid.uuid4()}/sessions/{uuid.uuid4()}/{uuid.uuid4()}.png"


def read(store: SupabaseImageStore, path: str = PATH) -> Image | None:
    return asyncio.run(store.read(path))


def test_AM01_an_uploaded_image_is_read_with_its_stored_type() -> None:
    storage = FakeStorage()
    storage.put(PATH, PNG, "image/png")

    image = read(SupabaseImageStore(storage))

    assert image == Image(data=PNG, mime_type="image/png")
    assert storage.infos == [PATH]
    assert storage.downloads == [PATH]


def test_AM01_no_object_is_none_and_nothing_is_downloaded() -> None:
    # AC-10
    storage = FakeStorage()

    assert read(SupabaseImageStore(storage)) is None
    assert storage.downloads == []


@pytest.mark.parametrize(
    "path",
    [
        "not-a-uuid/sessions/x/a.png",
        f"{uuid.uuid4()}/sessions/{uuid.uuid4()}/../a.png",
        f"{uuid.uuid4()}/{uuid.uuid4()}/{uuid.uuid4()}.png",  # a material path, not a session
    ],
    ids=["bad-tenant", "dot-dot", "material-path"],
)
def test_SA06_a_path_that_is_not_an_upload_path_never_reaches_storage(path: str) -> None:
    # spec §2.2 item 2
    storage = FakeStorage()
    storage.put(path, PNG, "image/png")

    assert read(SupabaseImageStore(storage), path) is None
    assert storage.calls == 0


def test_TM21_an_object_that_is_not_an_image_is_refused_and_not_downloaded() -> None:
    # AC-11 · spec §10 item 1 (Junior 2026-12-08): 422 unsupported_type at the router
    storage = FakeStorage()
    storage.put(PATH, b"OggS", "audio/webm")

    with pytest.raises(NotAnImageError):
        read(SupabaseImageStore(storage))
    assert storage.downloads == []


@pytest.mark.parametrize(
    ("size", "allowed"),
    [(LIMIT - 1, True), (LIMIT, True), (LIMIT + 1, False)],
    ids=["limit-1", "limit", "limit+1"],
)
def test_TM21_metadata_size_boundary_at_max_image_mb(size: int, allowed: bool) -> None:
    # AC-boundary-read · the metadata decides before any download
    storage = FakeStorage()
    storage.put(PATH, PNG, "image/png", size=size)
    store = SupabaseImageStore(storage)

    if allowed:
        assert read(store) == Image(data=PNG, mime_type="image/png")
        assert storage.downloads == [PATH]
    else:
        with pytest.raises(ImageTooLargeError):
            read(store)
        assert storage.downloads == []


@pytest.mark.parametrize("where", ["metadata", "download"])
def test_TM06_a_storage_failure_is_not_a_missing_file(where: str) -> None:
    # AC-12 · "down" must not look like "not found" (404)
    storage = FakeStorage()
    storage.put(PATH, PNG, "image/png")
    storage.fail_info = where == "metadata"
    storage.fail_download = where == "download"

    with pytest.raises(StorageUnavailableError):
        read(SupabaseImageStore(storage))


# --- get_image_store (AC-13) ------------------------------------------------------------------


def test_TM06_on_a_local_machine_the_store_is_the_local_folder(tmp_path: Path) -> None:
    assert isinstance(get_image_store(True, tmp_path, FakeStorage()), LocalImageStore)


def test_TM06_with_a_user_outside_local_the_store_is_supabase(tmp_path: Path) -> None:
    assert isinstance(get_image_store(False, tmp_path, FakeStorage()), SupabaseImageStore)


def test_TM06_without_a_user_outside_local_there_is_no_store(tmp_path: Path) -> None:
    assert get_image_store(False, tmp_path, None) is None


# --- added after /code-review of #198 (Junior 2026-12-08) -------------------------------------


class _Bucket:
    def __init__(self, entries: list[dict]) -> None:
        self._entries = entries

    def list(self, folder: str, options: dict) -> list[dict]:
        return self._entries


class _Client:
    """Only `storage.from_(bucket).list(...)`, as `SupabaseMaterialStorage.object_info` uses."""

    def __init__(self, entries: list[dict]) -> None:
        self.storage = self
        self._bucket = _Bucket(entries)

    def from_(self, bucket: str) -> _Bucket:
        return self._bucket


@pytest.mark.parametrize(
    "metadata", [{"mimetype": "image/png"}, {"size": 10}, {"size": "x", "mimetype": "image/png"}]
)
def test_TM06_metadata_storage_cannot_read_is_a_storage_failure(metadata: dict) -> None:
    # AC-12b · spec §2.2 item 5: 503, never 500
    name = PATH.rsplit("/", 1)[1]
    storage = SupabaseMaterialStorage(lambda: _Client([{"name": name, "metadata": metadata}]))

    with pytest.raises(StorageUnavailableError):
        read(SupabaseImageStore(storage))
