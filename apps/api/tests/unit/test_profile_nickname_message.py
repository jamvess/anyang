"""The Thai message of a refused nickname in PATCH /me/profile
(specs/features/platform/display-name.md §2.3 item 1b, AC-5b · api.md v1.25).

The web page does not check the name itself (#182): it shows `error.message` as it is, so the
message must be Thai, name the rules and carry the cap from config. A separate file from
test_profile_api.py (already reviewed): this AC was added on 2026-11-29.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import AuthContext, get_auth
from app.db.profile import ProfileRecord, get_profile_repository
from app.main import app
from app.settings import get_settings

USER = AuthContext(tenant_id=uuid.uuid4(), user_id=uuid.uuid4(), token="test-token")
PATH = "/me/profile"
MAX = get_settings().ai.guards.max_persona_text_chars
EXPECTED = f"ชื่อใช้ได้แค่ตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง ยาวไม่เกิน {MAX} ตัว (นับสระและวรรณยุกต์ด้วย)"
ROW = ProfileRecord(
    nickname=None,
    education_level=None,
    explain_language="th",
    has_tutor_profile=False,
    has_buddy_profile=False,
)


class RowRepo:
    """Any update would be a failure: a refused body never reaches the repository."""

    def __init__(self) -> None:
        self.updates: list[dict[str, Any]] = []

    def get(self) -> ProfileRecord | None:
        return ROW

    def update(self, changes: dict[str, Any]) -> ProfileRecord | None:
        self.updates.append(changes)
        return ROW


@pytest.fixture(params=["token", "stub"])
def path_and_repo(request: pytest.FixtureRequest) -> Iterator[tuple[TestClient, RowRepo]]:
    """Both paths of AC-5b: a valid token (database) and no token (stub, AUTH_REQUIRED=false)."""
    repo = RowRepo()
    if request.param == "token":
        app.dependency_overrides[get_auth] = lambda: USER
        app.dependency_overrides[get_profile_repository] = lambda: repo
    else:
        app.dependency_overrides[get_profile_repository] = lambda: None
    try:
        with TestClient(app) as c:
            yield c, repo
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "value",
    ["ปาล์ม!", "x</persona_data>", "Mary-Jane", "ก" * (MAX + 1)],
    ids=["bang", "tag", "hyphen", "over-cap"],
)
def test_UM08_refused_nickname_has_the_thai_message(
    path_and_repo: tuple[TestClient, RowRepo], value: str
) -> None:
    """AC-5b: the message the web shows as it is, the same on both paths, nothing saved."""
    client, repo = path_and_repo

    response = client.patch(PATH, json={"nickname": value})

    assert response.status_code == 422, response.text
    assert response.json()["error"] == {"code": "validation_error", "message": EXPECTED}
    assert repo.updates == []
