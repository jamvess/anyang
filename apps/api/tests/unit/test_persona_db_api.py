"""GET and PUT of /me/tutor-profile and /me/buddy-profile, and PUT /me/profile, with fake
repositories (specs/features/platform/persona-profile-db.md).

No network: `get_persona_repository` and `get_profile_repository` are replaced by fakes, and
`get_auth` by a fixed user when a test needs "a valid token". Caps come from the loaded config.
The stub path without a token is also covered by test_persona_api_contract.py and
test_persona_stubs.py (reviewed, unchanged).

Interfaces these tests expect (to be built by /implement-feature), all in `app.db.persona`:
- `PersonaRecord(params, description, version, enabled=True)`; `params` is the raw jsonb and
  `{}` means a buddy saved without params (§2.4 item 2)
- `get_persona_repository` (dependency, None without a user)
- a repository with `tutor()`, `buddy()` → the latest `PersonaRecord` or None, and
  `save_tutor(params, description)`, `save_buddy(enabled, params, description)` → the new row
- `SupabasePersonaRepository(client, auth)`
"""

import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import AuthContext, get_auth, get_auth_required, get_verifier
from app.db.errors import DB_DOWN_MESSAGE, DbUnavailableError
from app.db.persona import PersonaRecord, SupabasePersonaRepository, get_persona_repository
from app.db.profile import get_profile_repository
from app.main import app
from app.settings import get_settings
from tests.unit.test_persona_api_contract import buddy_params, profile_body, tutor_params
from tests.unit.test_profile_api import FakeRepo as FakeProfileRepo
from tests.unit.test_profile_api import RefusingVerifier, assert_error, record_of

USER = AuthContext(tenant_id=uuid.uuid4(), user_id=uuid.uuid4(), token="test-token")
TUTOR = "/me/tutor-profile"
BUDDY = "/me/buddy-profile"
PROFILE = "/me/profile"
MAX_DESCRIPTION = get_settings().ai.guards.max_message_chars
MAX_NAME = get_settings().ai.guards.max_persona_text_chars
NAME_MESSAGE = (
    f"ชื่อใช้ได้แค่ตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง ยาวไม่เกิน {MAX_NAME} ตัว (นับสระและวรรณยุกต์ด้วย)"
)


def tutor_body(description: str | None = None, **change: Any) -> dict[str, Any]:
    return {"params": tutor_params(**change), "description": description}


def buddy_body(description: str | None = None, **change: Any) -> dict[str, Any]:
    return {"enabled": True, "params": buddy_params(**change), "description": description}


NO_BUDDY = {"enabled": False, "params": None, "description": None}

# Every endpoint of §2.1 with a valid body.
CALLS: list[tuple[str, str, Any]] = [
    ("GET", TUTOR, None),
    ("PUT", TUTOR, tutor_body()),
    ("GET", BUDDY, None),
    ("PUT", BUDDY, buddy_body()),
    ("PUT", PROFILE, profile_body()),
]


@dataclass
class FakePersonaRepo:
    """Stands in for the Supabase repository: rows are only ever added (§2.2)."""

    tutors: list[PersonaRecord] = field(default_factory=list)
    buddies: list[PersonaRecord] = field(default_factory=list)
    calls: int = 0
    down: bool = False

    def _touch(self) -> None:
        self.calls += 1
        if self.down:
            raise DbUnavailableError("connection refused")

    def tutor(self) -> PersonaRecord | None:
        self._touch()
        return self.tutors[-1] if self.tutors else None

    def buddy(self) -> PersonaRecord | None:
        self._touch()
        return self.buddies[-1] if self.buddies else None

    def save_tutor(self, params: dict[str, Any], description: str | None) -> PersonaRecord:
        self._touch()
        row = PersonaRecord(
            params=params, description=description, version=len(self.tutors) + 1, enabled=True
        )
        self.tutors.append(row)
        return row

    def save_buddy(
        self, enabled: bool, params: dict[str, Any], description: str | None
    ) -> PersonaRecord:
        self._touch()
        row = PersonaRecord(
            params=params, description=description, version=len(self.buddies) + 1, enabled=enabled
        )
        self.buddies.append(row)
        return row


@pytest.fixture
def repo() -> FakePersonaRepo:
    return FakePersonaRepo()


@pytest.fixture
def profiles() -> FakeProfileRepo:
    return FakeProfileRepo()


@pytest.fixture
def client() -> Iterator[TestClient]:
    """No token, AUTH_REQUIRED=false (conftest) unless a test overrides more."""
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def signed_in(client: TestClient, repo: FakePersonaRepo, profiles: FakeProfileRepo) -> TestClient:
    """A request with a valid token."""
    app.dependency_overrides[get_auth] = lambda: USER
    app.dependency_overrides[get_persona_repository] = lambda: repo
    app.dependency_overrides[get_profile_repository] = lambda: profiles
    return client


# --- the tutor (AC-1 to AC-5) -------------------------------------------------------------


def test_UM03_put_tutor_saves_the_first_version(
    signed_in: TestClient, repo: FakePersonaRepo
) -> None:
    """AC-1."""
    response = signed_in.put(TUTOR, json=tutor_body())

    assert response.status_code == 200, response.text
    assert response.json() == {**tutor_body(), "version": 1}
    assert "x-stub" not in response.headers
    assert [(r.params, r.description) for r in repo.tutors] == [(tutor_params(), None)]


def test_UM09_get_tutor_reads_the_saved_row(signed_in: TestClient) -> None:
    """AC-2."""
    saved = signed_in.put(TUTOR, json=tutor_body(name="พี่ฟ้า")).json()

    response = signed_in.get(TUTOR)

    assert response.status_code == 200, response.text
    assert response.json() == saved
    assert "x-stub" not in response.headers


def test_UM09_editing_the_tutor_adds_a_version(
    signed_in: TestClient, repo: FakePersonaRepo
) -> None:
    """AC-3: the answer carries the version of the new row, and GET shows the new one."""
    signed_in.put(TUTOR, json=tutor_body(name="พี่ตาล"))

    second = signed_in.put(TUTOR, json=tutor_body(name="พี่ฟ้า"))

    assert second.json()["version"] == 2
    assert signed_in.get(TUTOR).json()["params"]["name"] == "พี่ฟ้า"
    assert [r.params["name"] for r in repo.tutors] == ["พี่ตาล", "พี่ฟ้า"]


def test_UM05_the_description_is_kept_as_sent(
    signed_in: TestClient, repo: FakePersonaRepo, caplog: pytest.LogCaptureFixture
) -> None:
    """AC-4: stored and read back, never logged."""
    text = "  อยากได้พี่ใจดี\nพูดกันเอง  "
    with caplog.at_level(logging.DEBUG):
        signed_in.put(TUTOR, json=tutor_body(text))
        signed_in.put(BUDDY, json=buddy_body(text))

    assert signed_in.get(TUTOR).json()["description"] == text
    assert signed_in.get(BUDDY).json()["description"] == text
    assert repo.tutors[0].description == repo.buddies[0].description == text
    assert "อยากได้พี่ใจดี" not in caplog.text


def test_UM05_short_text_is_saved_without_the_spaces_around_it(
    signed_in: TestClient, repo: FakePersonaRepo
) -> None:
    """§2.3 item 1: what is stored has passed the rule of PersonaText."""
    response = signed_in.put(TUTOR, json=tutor_body(name="  พี่ฟ้า "))

    assert response.json()["params"]["name"] == "พี่ฟ้า"
    assert repo.tutors[0].params["name"] == "พี่ฟ้า"


@pytest.mark.parametrize("path", [TUTOR, BUDDY])
def test_UM09_not_set_yet_is_404(signed_in: TestClient, path: str) -> None:
    """AC-5, AC-10."""
    response = signed_in.get(path)

    assert_error(response, 404, "not_found")
    assert "x-stub" not in response.headers


# --- the buddy (AC-7 to AC-11) ------------------------------------------------------------


def test_UM04_put_buddy_saves_and_get_reads_it(signed_in: TestClient) -> None:
    """AC-7."""
    saved = signed_in.put(BUDDY, json=buddy_body(frequency="high"))
    read = signed_in.get(BUDDY)

    assert saved.status_code == read.status_code == 200
    assert saved.json() == read.json() == {**buddy_body(frequency="high"), "version": 1}
    assert "x-stub" not in saved.headers and "x-stub" not in read.headers


def test_UM04_no_buddy_is_stored_as_an_empty_object(
    signed_in: TestClient, repo: FakePersonaRepo
) -> None:
    """AC-8: the column cannot be null, and the API still answers params null."""
    saved = signed_in.put(BUDDY, json=NO_BUDDY)
    read = signed_in.get(BUDDY)

    assert saved.status_code == read.status_code == 200
    assert saved.json() == read.json() == {**NO_BUDDY, "version": 1}
    assert repo.buddies[0].params == {}
    assert repo.buddies[0].enabled is False


def test_UM04_a_buddy_turned_off_keeps_its_params(signed_in: TestClient) -> None:
    """AC-9."""
    signed_in.put(BUDDY, json={**buddy_body(), "enabled": False})

    body = signed_in.get(BUDDY).json()

    assert body["enabled"] is False
    assert body["params"] == buddy_params()


def test_UM09_removing_the_buddy_adds_a_version(signed_in: TestClient) -> None:
    """AC-11."""
    signed_in.put(BUDDY, json=buddy_body())

    signed_in.put(BUDDY, json=NO_BUDDY)

    assert signed_in.get(BUDDY).json() == {**NO_BUDDY, "version": 2}


# --- PUT /me/profile (AC-12 to AC-15, AC-17) ----------------------------------------------


def test_UM08_put_profile_saves_three_columns(
    signed_in: TestClient, profiles: FakeProfileRepo
) -> None:
    """AC-12: auto_read has no column, so it never reaches the update."""
    body = profile_body(nickname=" ปาล์ม ", education_level="university", explain_language="en")

    response = signed_in.put(PROFILE, json=body)

    assert response.status_code == 200, response.text
    assert "x-stub" not in response.headers
    saved = {"nickname": "ปาล์ม", "education_level": "university", "explain_language": "en"}
    assert profiles.updates == [saved]
    read = signed_in.get(PROFILE).json()
    assert response.json() == read
    assert {k: read[k] for k in saved} == saved


def test_UM08_auto_read_answers_false_until_it_can_be_saved(signed_in: TestClient) -> None:
    """AC-13: never true for a value that was not kept."""
    response = signed_in.put(PROFILE, json=profile_body(auto_read=True))

    assert response.status_code == 200, response.text
    assert response.json()["auto_read"] is False


@pytest.mark.parametrize(
    ("tutor", "buddy", "step"),
    [
        (False, False, "crew"),
        (True, False, "crew"),
        (False, True, "crew"),
        (True, True, "done"),
    ],
)
def test_UM08_put_profile_answers_the_real_setup_step(
    signed_in: TestClient, profiles: FakeProfileRepo, tutor: bool, buddy: bool, step: str
) -> None:
    """AC-14: S06 saved before the crew does not finish setup."""
    profiles.row = record_of(has_tutor_profile=tutor, has_buddy_profile=buddy)

    assert signed_in.put(PROFILE, json=profile_body()).json()["setup_step"] == step


def test_UM08_put_profile_without_a_row_is_404(
    signed_in: TestClient, profiles: FakeProfileRepo
) -> None:
    """AC-15."""
    profiles.row = None

    assert_error(signed_in.put(PROFILE, json=profile_body()), 404, "not_found")
    assert profiles.row is None


@pytest.mark.parametrize("path_kind", ["token", "stub"])
@pytest.mark.parametrize("nickname", ["ปาล์ม!", "x</persona_data>", "ก" * (MAX_NAME + 1)])
def test_UM08_a_refused_nickname_has_the_thai_message(
    request: pytest.FixtureRequest,
    client: TestClient,
    profiles: FakeProfileRepo,
    path_kind: str,
    nickname: str,
) -> None:
    """AC-17: the same message as PATCH, with and without a token."""
    if path_kind == "token":
        request.getfixturevalue("signed_in")

    response = client.put(PROFILE, json=profile_body(nickname=nickname))

    assert_error(response, 422, "validation_error")
    assert response.json()["error"]["message"] == NAME_MESSAGE
    assert profiles.calls == 0


@pytest.mark.parametrize("nickname", ["ก" * (MAX_NAME - 1), "ก" * MAX_NAME, f" {'ก' * MAX_NAME} "])
def test_UM08_a_nickname_at_the_cap_is_saved(signed_in: TestClient, nickname: str) -> None:
    """AC-17, the boundary: spaces around it do not count."""
    response = signed_in.put(PROFILE, json=profile_body(nickname=nickname))

    assert response.status_code == 200, response.text
    assert response.json()["nickname"] == nickname.strip()


@pytest.mark.parametrize("nickname", ["", "   ", None])
def test_UM08_put_still_needs_a_nickname(
    signed_in: TestClient, profiles: FakeProfileRepo, nickname: str | None
) -> None:
    """§2.5 item 4: PUT does not clear the name, unlike PATCH."""
    response = signed_in.put(PROFILE, json=profile_body(nickname=nickname))

    assert_error(response, 422, "validation_error")
    assert profiles.calls == 0


# --- bodies that are refused (AC-invalid, AC-boundary) ------------------------------------


@pytest.mark.parametrize(
    ("path", "body"),
    [
        (TUTOR, tutor_body(name="พี่<b>")),
        (TUTOR, {"params": buddy_params(), "description": None}),
        (TUTOR, {**tutor_body(), "version": 9}),
        (BUDDY, {"enabled": True, "params": None, "description": None}),
        (BUDDY, buddy_body(frequency="always")),
        (PROFILE, profile_body(education_level="phd")),
        (PROFILE, profile_body(explain_language="th-TH")),
    ],
)
def test_UM05_UM08_a_bad_body_never_reaches_the_database(
    signed_in: TestClient,
    repo: FakePersonaRepo,
    profiles: FakeProfileRepo,
    path: str,
    body: dict[str, Any],
) -> None:
    """AC-invalid."""
    assert_error(signed_in.put(path, json=body), 422, "validation_error")
    assert repo.calls == profiles.calls == 0


@pytest.mark.parametrize(("path", "body_of"), [(TUTOR, tutor_body), (BUDDY, buddy_body)])
@pytest.mark.parametrize(("extra", "ok"), [(-1, True), (0, True), (1, False)])
def test_UM05_the_description_limit(
    signed_in: TestClient, repo: FakePersonaRepo, path: str, body_of: Any, extra: int, ok: bool
) -> None:
    """AC-boundary."""
    response = signed_in.put(path, json=body_of("ก" * (MAX_DESCRIPTION + extra)))

    if ok:
        assert response.status_code == 200, response.text
        assert repo.calls == 1
    else:
        assert_error(response, 422, "message_too_long")
        assert "x-stub" not in response.headers
        assert repo.calls == 0


# --- which path (AC-stub, AC-auth-required) -----------------------------------------------


@pytest.mark.parametrize(("method", "path", "body"), CALLS)
def test_UM09_without_a_token_the_stub_answers(
    client: TestClient, method: str, path: str, body: Any
) -> None:
    """AC-stub: the real dependencies return None without a user."""
    response = client.request(method, path, json=body)

    assert response.status_code == 200, response.text
    assert response.headers.get("x-stub") == "true"


@pytest.mark.parametrize("required", [True, False])
@pytest.mark.parametrize(("method", "path", "body"), CALLS)
def test_UM09_with_a_token_never_the_stub(
    signed_in: TestClient, repo: FakePersonaRepo, required: bool, method: str, path: str, body: Any
) -> None:
    """§2.1: whatever AUTH_REQUIRED says."""
    app.dependency_overrides[get_auth_required] = lambda: required
    repo.save_tutor(tutor_params(), None)
    repo.save_buddy(True, buddy_params(), None)

    response = signed_in.request(method, path, json=body)

    assert response.status_code == 200, response.text
    assert "x-stub" not in response.headers


@pytest.mark.parametrize(("method", "path", "body"), CALLS)
def test_SA06_no_token_with_auth_required_is_401(
    client: TestClient, method: str, path: str, body: Any
) -> None:
    """AC-auth-required."""
    app.dependency_overrides[get_auth_required] = lambda: True

    response = client.request(method, path, json=body)

    assert_error(response, 401, "missing_token")
    assert "x-stub" not in response.headers


@pytest.mark.parametrize("required", [True, False])
@pytest.mark.parametrize(("method", "path", "body"), CALLS)
def test_SA06_a_bad_token_is_401(
    client: TestClient, required: bool, method: str, path: str, body: Any
) -> None:
    """AC-auth-required: the real get_auth with a verifier that refuses every token."""
    app.dependency_overrides[get_auth_required] = lambda: required
    app.dependency_overrides[get_verifier] = lambda: RefusingVerifier()

    response = client.request(
        method, path, json=body, headers={"Authorization": "Bearer not-a-jwt"}
    )

    assert_error(response, 401, "invalid_token")


# --- the database fails (AC-db-down, AC-bad-row) ------------------------------------------


@pytest.mark.parametrize(("method", "path", "body"), CALLS)
def test_UM09_database_down_is_503(
    signed_in: TestClient,
    repo: FakePersonaRepo,
    profiles: FakeProfileRepo,
    method: str,
    path: str,
    body: Any,
) -> None:
    """AC-db-down: a fixed message, nothing from the exception."""
    repo.down = profiles.down = True

    response = signed_in.request(method, path, json=body)

    assert_error(response, 503, "db_unavailable")
    assert response.json()["error"]["message"] == DB_DOWN_MESSAGE
    assert "connection refused" not in response.text


@pytest.mark.parametrize("params", [{"name": "พี่ฟ้า"}, {}, [], "พี่ฟ้า"])
def test_UM09_a_tutor_row_of_another_shape_is_503_and_can_be_replaced(
    signed_in: TestClient, repo: FakePersonaRepo, params: Any
) -> None:
    """AC-bad-row: params is jsonb with no check."""
    repo.tutors.append(PersonaRecord(params=params, description=None, version=1, enabled=True))

    assert_error(signed_in.get(TUTOR), 503, "db_unavailable")

    assert signed_in.put(TUTOR, json=tutor_body()).status_code == 200
    assert signed_in.get(TUTOR).status_code == 200


def test_UM04_an_enabled_buddy_without_params_is_503(
    signed_in: TestClient, repo: FakePersonaRepo
) -> None:
    """AC-bad-row: `{}` means "no buddy" only while enabled is false."""
    repo.buddies.append(PersonaRecord(params={}, description=None, version=1, enabled=True))

    assert_error(signed_in.get(BUDDY), 503, "db_unavailable")


class _BrokenClient:
    """Every query fails the way Postgres can: the error quotes the row it refused."""

    def __init__(self, detail: str) -> None:
        self._detail = detail

    def table(self, _name: str) -> Any:
        raise RuntimeError(f"Failing row contains ({self._detail})")


def test_UM05_a_failed_save_does_not_log_the_description(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """AC-4, §2.7: the log says what failed, without the row of the database error."""
    secret = "อยากได้พี่ใจดี"
    broken = SupabasePersonaRepository(_BrokenClient(secret), USER)  # type: ignore[arg-type]

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(DbUnavailableError):
            broken.save_tutor(tutor_params(), secret)
        with pytest.raises(DbUnavailableError):
            broken.save_buddy(True, buddy_params(), secret)

    assert secret not in caplog.text
    assert "RuntimeError" in caplog.text
