"""Shared fake of Supabase Storage for the storage-image-store tests
(specs/features/check/storage-image-store.md §8). Not a test module (no `test_` prefix), so
pytest does not collect it.

The fake has the methods of `app.services.material_storage.MaterialStorage` plus `download`,
which `SupabaseMaterialStorage` gains for `SupabaseImageStore` (spec §2.2). It counts every call,
so a test can assert that Storage was not touched.
"""

from dataclasses import dataclass, field

from app.services.material_storage import StorageUnavailableError, StoredObject

SIGNED = "https://storage.test/object/upload/sign/materials/{path}?token=t"


@dataclass
class FakeStorage:
    # path -> (bytes, content type as Storage recorded it)
    objects: dict[str, tuple[bytes, str]] = field(default_factory=dict)
    # path -> size the metadata reports, when it differs from len(bytes) (boundary rows)
    reported_size: dict[str, int] = field(default_factory=dict)
    signed: list[str] = field(default_factory=list)
    infos: list[str] = field(default_factory=list)
    downloads: list[str] = field(default_factory=list)
    fail_sign: bool = False
    fail_info: bool = False
    fail_download: bool = False

    def put(self, path: str, data: bytes, content_type: str, size: int | None = None) -> None:
        self.objects[path] = (data, content_type)
        if size is not None:
            self.reported_size[path] = size

    @property
    def calls(self) -> int:
        return len(self.signed) + len(self.infos) + len(self.downloads)

    def signed_upload_url(self, path: str) -> str:
        self.signed.append(path)
        if self.fail_sign:
            raise StorageUnavailableError("storage sign upload")
        return SIGNED.format(path=path)

    def object_info(self, path: str) -> StoredObject | None:
        self.infos.append(path)
        if self.fail_info:
            raise StorageUnavailableError("storage list")
        found = self.objects.get(path)
        if found is None:
            return None
        data, content_type = found
        return StoredObject(
            size_bytes=self.reported_size.get(path, len(data)), content_type=content_type
        )

    def download(self, path: str) -> bytes:
        self.downloads.append(path)
        if self.fail_download:
            raise StorageUnavailableError("storage download")
        return self.objects[path][0]

    def remove(self, path: str) -> None:
        self.objects.pop(path, None)
