"""PUT /exam-preps/{prep_id}/topics/{topic_id}/self-rating without a database
(specs/features/planner/self-rating-stars.md §2.1, §6 · AC-15, AC-17, 503).

The database cases (AC-12 to AC-16, AC-db, AC-tenant) are in
tests/integration/test_self_rating_db.py.

Interfaces these tests expect (to be built by /implement-feature):
- `app/db/self_rating.py`: `get_self_rating_repository` (FastAPI dependency) returning an
  object with `rate(prep_id: UUID, topic_id: UUID, stars: int) -> ProgressTopic`, which raises
  `DbUnavailableError` when the database is down
- the router validates `{stars}` before it calls the repository
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient

from app.auth import AuthContext, get_auth, get_auth_required
from app.db.exam_preps import DbUnavailableError
from app.db.self_rating import get_self_rating_repository
from app.main import app
from app.models.room import ProgressTopic
from app.settings import get_settings

USER = AuthContext(tenant_id=uuid.uuid4(), user_id=uuid.uuid4(), token="test-token")
PREP, TOPIC = uuid.uuid4(), uuid.uuid4()
URL = f"/exam-preps/{PREP}/topics/{TOPIC}/self-rating"
MAX = get_settings().learning.self_rating.max_stars


@dataclass
class RecordingRepo:
    calls: list[tuple[uuid.UUID, uuid.UUID, int]] = field(default_factory=list)
    down: bool = False

    def rate(self, prep_id: uuid.UUID, topic_id: uuid.UUID, stars: int) -> ProgressTopic:
        if self.down:
            raise DbUnavailableError("upsert topic_progress")
        self.calls.append((prep_id, topic_id, stars))
        return ProgressTopic(
            id=str(topic_id),
            name="ลิมิต",
            mastery_stars=stars,
            importance=3,
            level="not_started",
            review_due=False,
            origin="doc",
        )


@pytest.fixture
def ratings() -> RecordingRepo:
    return RecordingRepo()


@pytest.fixture
def client(ratings: RecordingRepo) -> Iterator[TestClient]:
    app.dependency_overrides[get_self_rating_repository] = lambda: ratings
    app.dependency_overrides[get_auth] = lambda: USER
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("stars", [1, MAX], ids=["lowest", "highest"])
def test_PM08_self_rating_edges_are_accepted(
    client: TestClient, ratings: RecordingRepo, stars: int
) -> None:
    # AC-15 (edges): 1 and max_stars are valid
    response = client.put(URL, json={"stars": stars})
    assert response.status_code == 200, response.text
    assert response.json()["mastery_stars"] == stars
    assert ratings.calls == [(PREP, TOPIC, stars)]


@pytest.mark.parametrize(
    "body",
    [{"stars": 0}, {"stars": MAX + 1}, {"stars": 2.5}, {"stars": "3"}, {}, {"stars": None}],
    ids=["zero", "above max", "fraction", "string", "missing", "null"],
)
def test_PM08_self_rating_validation(client: TestClient, ratings: RecordingRepo, body) -> None:
    # AC-15: 422 validation_error and nothing is written
    response = client.put(URL, json=body)
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_error"
    assert ratings.calls == []


def test_PM08_self_rating_db_down_is_503(client: TestClient, ratings: RecordingRepo) -> None:
    ratings.down = True
    response = client.put(URL, json={"stars": 3})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "db_unavailable"


def test_PM08_self_rating_requires_token(ratings: RecordingRepo) -> None:
    # AC-17: no token with AUTH_REQUIRED → 401 and nothing is written
    app.dependency_overrides[get_self_rating_repository] = lambda: ratings
    app.dependency_overrides[get_auth_required] = lambda: True
    try:
        with TestClient(app) as c:
            response = c.put(URL, json={"stars": 3})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 401
    assert ratings.calls == []
