"""Room images on real Supabase Storage: each tenant reaches only its own
(specs/features/check/storage-image-store.md AC-tenant · SA-06).

Runs against the Supabase stack of .env or CI, like test_materials_storage_db.py, and needs the
bucket and policies of migration 0008. Users are made with the admin API (each gets a personal
tenant) and deleted afterwards with their objects. No AI and no API: the store and the storage
use the user's JWT directly, as the API does for a request.

Interfaces these tests expect (to be built by /implement-feature):
- `SupabaseMaterialStorage.download(path) -> bytes`
- `app.services.storage_image_store.SupabaseImageStore(storage).read(path)`
"""

import asyncio
import uuid
from collections.abc import Callable, Iterator

import httpx
import pytest
from supabase import Client

from app.ai.gateway import Image
from app.services.ingestion import MATERIALS_BUCKET
from app.services.material_storage import StorageUnavailableError, SupabaseMaterialStorage
from app.services.storage_image_store import SupabaseImageStore
from tests.integration import test_materials_storage_db as materials
from tests.integration.test_materials_storage_db import User

admin = materials.admin
PNG = b"\x89PNG\r\n\x1a\n room canvas"


@pytest.fixture(scope="module")
def make_user(admin: Client) -> Iterator[Callable[[], User]]:
    """As in test_materials_storage_db.py, but cleans `{tenant}/sessions/{session}/…`."""
    created: list[User] = []

    def make() -> User:
        email = f"room-images-{uuid.uuid4().hex}@example.test"
        password = uuid.uuid4().hex
        user_id = admin.auth.admin.create_user(
            {"email": email, "password": password, "email_confirm": True}
        ).user.id
        tenant_id = (
            admin.table("memberships")
            .select("tenant_id")
            .eq("user_id", user_id)
            .single()
            .execute()
            .data["tenant_id"]
        )
        token = (
            materials.anon()
            .auth.sign_in_with_password({"email": email, "password": password})
            .session.access_token
        )
        user = User(user_id, tenant_id, token)
        created.append(user)
        return user

    try:
        yield make
    finally:
        bucket = admin.storage.from_(MATERIALS_BUCKET)
        for user in created:
            sessions = f"{user.tenant_id}/sessions"
            for session in bucket.list(sessions):
                folder = f"{sessions}/{session['name']}"
                names = [f"{folder}/{o['name']}" for o in bucket.list(folder)]
                if names:
                    bucket.remove(names)
            admin.auth.admin.delete_user(user.user_id)
            admin.table("tenants").delete().eq("id", user.tenant_id).execute()


def session_path(user: User) -> str:
    return f"{user.tenant_id}/sessions/{uuid.uuid4()}/{uuid.uuid4()}.png"


@pytest.fixture
def a_image(make_user: Callable[[], User]) -> tuple[User, str]:
    """User A asks for a signed URL with their JWT and PUTs a PNG, like the browser."""
    a = make_user()
    path = session_path(a)
    url = SupabaseMaterialStorage(a.client()).signed_upload_url(path)
    put = httpx.put(url, content=PNG, headers={"Content-Type": "image/png"}, timeout=60)
    assert put.status_code == 200, put.text
    return a, path


def read_as(user: User, path: str) -> Image | None:
    return asyncio.run(SupabaseImageStore(SupabaseMaterialStorage(user.client())).read(path))


def test_SA06_the_owner_reads_their_room_image(a_image: tuple[User, str]) -> None:
    a, path = a_image

    assert read_as(a, path) == Image(data=PNG, mime_type="image/png")


def test_SA06_another_tenant_cannot_read_the_room_image(
    a_image: tuple[User, str], make_user: Callable[[], User]
) -> None:
    _, path = a_image

    assert read_as(make_user(), path) is None


def test_SA06_another_tenant_cannot_sign_an_upload_under_the_owner_prefix(
    a_image: tuple[User, str], make_user: Callable[[], User]
) -> None:
    a, _ = a_image
    b = make_user()

    with pytest.raises(StorageUnavailableError):
        SupabaseMaterialStorage(b.client()).signed_upload_url(session_path(a))
