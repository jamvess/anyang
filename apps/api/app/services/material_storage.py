"""Supabase Storage for the material endpoints, with the user's JWT so the storage policies of
0008 decide which objects they reach (specs/features/exam-prep/materials-db.md §2.2).

Ingestion reads the same bucket with the service role (`material_files.SupabaseMaterialFiles`).
The router depends on the `MaterialStorage` protocol through `get_material_storage`, so unit
tests swap in a fake. Any failure becomes `StorageUnavailableError`, which the API reports like
the database (`503 db_unavailable` · spec §10 item 3); details stay in the log.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Protocol

from fastapi import Depends
from storage3._sync.file_api import SyncBucketProxy
from supabase import Client

from app.auth import AuthContext, get_auth, get_user_db
from app.request_context import get_request_id
from app.services.ingestion import MATERIALS_BUCKET

log = logging.getLogger(__name__)


class StorageUnavailableError(Exception):
    """Storage could not be reached or refused the request."""


@dataclass(frozen=True)
class StoredObject:
    size_bytes: int
    content_type: str  # as Storage recorded it, from the upload's Content-Type


class MaterialStorage(Protocol):
    def signed_upload_url(self, path: str) -> str:
        """A one-time URL the browser PUTs the file to, without a token (no upsert)."""
        ...

    def object_info(self, path: str) -> StoredObject | None:
        """Size and type of the object, or None when nothing was uploaded there."""
        ...

    def remove(self, path: str) -> None: ...

    def download(self, path: str) -> bytes:
        """The object's bytes (room photos · storage-image-store.md §2.2)."""
        ...


def _unavailable(what: str, error: Exception) -> StorageUnavailableError:
    log.warning(
        "%s failed (request_id=%s): %s: %s", what, get_request_id(), type(error).__name__, error
    )
    return StorageUnavailableError(what)


class SupabaseMaterialStorage:
    """``client`` may be a function that builds it: then it is built on first use, inside the
    error handling, so a request that never touches Storage needs no Supabase settings and a
    client that cannot be built is 503, not 500 (as the room repository · commit 2520e5b)."""

    def __init__(self, client: Client | Callable[[], Client]) -> None:
        # A client object is never callable; anything callable is the factory (self-review).
        self._make = client if callable(client) else None
        self._client = None if callable(client) else client

    def _bucket(self) -> SyncBucketProxy:
        if self._client is None:
            assert self._make is not None
            self._client = self._make()
        return self._client.storage.from_(MATERIALS_BUCKET)

    def signed_upload_url(self, path: str) -> str:
        try:
            return self._bucket().create_signed_upload_url(path)["signed_url"]
        except Exception as error:
            raise _unavailable("storage sign upload", error) from error

    def object_info(self, path: str) -> StoredObject | None:
        folder, _, name = path.rpartition("/")
        try:
            found = self._bucket().list(folder, {"search": name})
            for item in found:
                # A search matches by prefix; an object has metadata, a folder does not.
                metadata = item.get("metadata")
                if item.get("name") == name and metadata:
                    # Inside the try: metadata it cannot read is a Storage failure (503), not
                    # a 500 (storage-image-store.md §2.2 item 5 · self-review #198).
                    return StoredObject(
                        size_bytes=int(metadata["size"]), content_type=str(metadata["mimetype"])
                    )
        except Exception as error:
            raise _unavailable("storage list", error) from error
        return None

    def remove(self, path: str) -> None:
        try:
            self._bucket().remove([path])
        except Exception as error:
            raise _unavailable("storage remove", error) from error

    def download(self, path: str) -> bytes:
        try:
            return self._bucket().download(path)
        except Exception as error:
            raise _unavailable("storage download", error) from error


def get_material_storage(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
) -> MaterialStorage | None:
    """Storage for this user, or None without a user (the router serves the stub). The client
    is built on first use (the room resolves this dependency for every message)."""
    return None if auth is None else SupabaseMaterialStorage(lambda: get_user_db(auth))
