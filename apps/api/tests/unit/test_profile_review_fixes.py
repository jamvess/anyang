"""Self-review fixes of PR #181 (specs/features/platform/display-name.md).

- AC-db-down: a profiles row outside the API enums is an unexpected row shape → 503, never 500.
- §2.3 item 1b: the Thai nickname message only when the name rule is the only error in the body.

A separate file: test_profile_api.py and test_profile_nickname_message.py are already reviewed.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import AuthContext, get_auth
from app.db.errors import DB_DOWN_MESSAGE
from app.db.profile import ProfileRecord, get_profile_repository
from app.main import app

USER = AuthContext(tenant_id=uuid.uuid4(), user_id=uuid.uuid4(), token="test-token")
PATH = "/me/profile"


def _row(**over: Any) -> ProfileRecord:
    values: dict[str, Any] = {
        "nickname": "ปาล์ม",
        "education_level": None,
        "explain_language": "th",
        "has_tutor_profile": False,
        "has_buddy_profile": False,
    }
    values.update(over)
    return ProfileRecord(**values)


class Repo:
    def __init__(self, row: ProfileRecord) -> None:
        self.row = row

    def get(self) -> ProfileRecord | None:
        return self.row

    def update(self, changes: dict[str, Any]) -> ProfileRecord | None:
        return self.row


@pytest.fixture
def with_row() -> Iterator[Any]:
    def use(row: ProfileRecord) -> TestClient:
        app.dependency_overrides[get_auth] = lambda: USER
        app.dependency_overrides[get_profile_repository] = lambda: Repo(row)
        return TestClient(app)

    try:
        yield use
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "over",
    [{"explain_language": "th-TH"}, {"education_level": "high_school_x"}],
    ids=["language", "education"],
)
@pytest.mark.parametrize("method", ["get", "patch"])
def test_UM09_a_row_outside_the_enums_is_503(
    with_row: Any, over: dict[str, Any], method: str
) -> None:
    client = with_row(_row(**over))

    if method == "get":
        response = client.get(PATH)
    else:
        response = client.patch(PATH, json={"nickname": "ปาล์ม"})

    assert response.status_code == 503, response.text
    assert response.json()["error"] == {"code": "db_unavailable", "message": DB_DOWN_MESSAGE}


def test_UM08_a_bad_name_with_another_error_lists_both(with_row: Any) -> None:
    client = with_row(_row())

    response = client.patch(PATH, json={"nickname": "ปาล์ม!", "foo": 1})

    assert response.status_code == 422, response.text
    message = response.json()["error"]["message"]
    assert "nickname" in message
    assert "foo" in message
