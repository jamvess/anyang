"""Room photos and canvas read from Supabase Storage with the user's JWT
(specs/features/check/storage-image-store.md §2.2 · AM-01, TM-21, SA-06).

The storage policies of 0008 decide which objects the user reaches; the router has already
checked that the path belongs to this tenant and session (`_own_upload`). The metadata is read
first, so an object that is not an image or is over `guards.max_image_mb` is never downloaded.
"""

import asyncio
from typing import Protocol

from app.ai.gateway import Image
from app.models.room import BYTES_PER_MB, UPLOAD_CONTENT_TYPES, bare_content_type
from app.services.dev_uploads import upload_path_ok
from app.services.material_storage import StoredObject
from app.settings import get_settings


class ImageTooLargeError(Exception):
    """The stored object is over `guards.max_image_mb` by its metadata (422 file_too_large)."""


class NotAnImageError(Exception):
    """The stored object is not an accepted image type (422 unsupported_type · spec §10 item 1)."""


class ImageStorage(Protocol):
    def object_info(self, path: str) -> StoredObject | None: ...

    def download(self, path: str) -> bytes: ...


class SupabaseImageStore:
    """`ImageStore` over Storage. A Storage failure raises `StorageUnavailableError` (503),
    never None, so "down" does not look like "not found"."""

    def __init__(self, storage: ImageStorage) -> None:
        self._storage = storage

    async def read(self, path: str) -> Image | None:
        if not upload_path_ok(path):
            return None
        info = await asyncio.to_thread(self._storage.object_info, path)
        if info is None:
            return None
        mime = bare_content_type(info.content_type)
        if mime not in UPLOAD_CONTENT_TYPES["image"]:
            raise NotAnImageError(info.content_type)
        if info.size_bytes > get_settings().ai.guards.max_image_mb * BYTES_PER_MB:
            raise ImageTooLargeError(str(info.size_bytes))
        data = await asyncio.to_thread(self._storage.download, path)
        return Image(data=data, mime_type=mime)
