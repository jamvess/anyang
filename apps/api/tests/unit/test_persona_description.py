"""A description Postgres cannot store (persona-profile-db.md §2.3 item 4 · self-review of
PR #214). No network: the fakes of test_persona_db_api.py.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.unit import test_persona_db_api as persona_api
from tests.unit.test_persona_db_api import BUDDY, TUTOR, FakePersonaRepo, buddy_body, tutor_body
from tests.unit.test_profile_api import assert_error

client = persona_api.client
profiles = persona_api.profiles
repo = persona_api.repo
signed_in = persona_api.signed_in


@pytest.mark.parametrize(("path", "body_of"), [(TUTOR, tutor_body), (BUDDY, buddy_body)])
def test_UM05_a_nul_character_is_the_users_error_not_the_databases(
    signed_in: TestClient, repo: FakePersonaRepo, path: str, body_of: Any
) -> None:
    """A text column cannot hold U+0000: 422, not a 503 that no retry can fix."""
    response = signed_in.put(path, json=body_of("ใจดี\x00 พูดช้าๆ"))

    assert_error(response, 422, "validation_error")
    assert repo.calls == 0


@pytest.mark.parametrize(("path", "body_of"), [(TUTOR, tutor_body), (BUDDY, buddy_body)])
def test_UM05_line_breaks_and_tabs_are_still_kept_as_sent(
    signed_in: TestClient, repo: FakePersonaRepo, path: str, body_of: Any
) -> None:
    text = "ใจดี\r\n\tพูดช้าๆ\n"

    response = signed_in.put(path, json=body_of(text))

    assert response.status_code == 200, response.text
    assert response.json()["description"] == text
