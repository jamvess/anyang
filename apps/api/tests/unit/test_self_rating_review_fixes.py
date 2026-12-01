"""Fixes from the self-review of PR #185 (specs/features/planner/self-rating-stars.md §2.1, §2.2,
§2.6 · AC-config).

- A rating saved while the room records an answer stays pending: `last_seen_at` is the time of
  the read, not of the write.
- `planner.self_rating_check_from_stars` above `self_rating.max_stars` fails at startup.
- The rating update filters on the user too (defence in depth over RLS), and a client that cannot
  be built is a 503, not a 500.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.auth import AuthContext
from app.db.errors import DbUnavailableError
from app.db.room_problems import ProgressFacts, get_problem_repository
from app.db.self_rating import SupabaseSelfRatingRepository
from app.domain.self_rating import is_pending
from app.main import app
from app.services import room_db_state
from app.services.dev_uploads import get_local_mode
from app.settings import LearningConfig, get_settings
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_progress_card_self_rating import RatedProblemRepo, rated_row
from tests.unit.test_room_answers_db import RIGHT_ROUND, factor_problem
from tests.unit.test_room_problems_api import LIMIT, generated, script

CFG = get_settings().learning

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in


class StepClock:
    """`datetime` for room_db_state: every `now()` is one second after the last, so the order of
    the read, the rating and the write does not depend on the resolution of the real clock."""

    t = datetime(2026, 12, 1, tzinfo=UTC)

    @classmethod
    def now(cls, tz: Any = None) -> datetime:
        cls.t += timedelta(seconds=1)
        return cls.t


@dataclass
class RatedWhileAnswering(RatedProblemRepo):
    """The learner taps a rating right after the room read the row."""

    rated_at: datetime | None = None

    def get_topic_progress(self, topic_id) -> ProgressFacts | None:
        facts = super().get_topic_progress(topic_id)
        self.rated_at = StepClock.t + timedelta(milliseconds=500)  # after every earlier now()
        return facts

    def save_topic_progress(self, **fields: Any) -> None:
        # the PUT landed between the read and this upsert; the upsert keeps its columns
        fields |= {"self_rating": 5, "self_rated_at": self.rated_at, "self_checked_at": None}
        super().save_topic_progress(**fields)


def test_PM08_rating_saved_during_an_answer_stays_pending(
    signed_in: TestClient, repo, fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(room_db_state, "datetime", StepClock)
    app.dependency_overrides[get_local_mode] = lambda: False
    problems = RatedWhileAnswering()
    app.dependency_overrides[get_problem_repository] = lambda: problems
    problems.rows[LIMIT.id] = rated_row(2, self_rated_at=None, self_rating=None)
    session = repo.add_session()
    problems.problems.append(factor_problem(session.id))
    script(fake, **RIGHT_ROUND, generate_problem=[generated()])

    room_api.send(signed_in, session.id, "x^2-49 = (x-7)(x+7)")

    row = problems.rows[LIMIT.id]
    assert row["last_seen_at"] is not None
    assert is_pending(row["self_rated_at"], row["last_seen_at"])


def test_PM08_check_from_stars_above_max_stars_fails_at_startup() -> None:
    data = CFG.model_dump()
    data["planner"]["self_rating_check_from_stars"] = CFG.self_rating.max_stars + 1
    with pytest.raises(ValidationError, match="self_rating_check_from_stars"):
        LearningConfig.model_validate(data)
    data["planner"]["self_rating_check_from_stars"] = CFG.self_rating.max_stars
    LearningConfig.model_validate(data)


class _Query:
    def __init__(self, calls: list[tuple[str, str]], data: list[dict[str, Any]]) -> None:
        self._calls, self._data = calls, data

    def __getattr__(self, name: str):
        def step(*args: Any, **_: Any) -> "_Query":
            if name == "eq":
                self._calls.append((args[0], args[1]))
            return self

        return step

    def execute(self) -> Any:
        return type("R", (), {"data": self._data})()


class _Client:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def table(self, name: str) -> _Query:
        data = {
            "exam_preps": [{"id": "p"}],
            "topics": [
                {
                    "id": str(LIMIT.id),
                    "name": "n",
                    "importance": 2,
                    "status": "active",
                    "origin": "doc",
                }
            ],
            "topic_progress": [{"level": "weak"}],
        }[name]
        return _Query(self.calls, data)


def auth() -> AuthContext:
    return AuthContext(user_id=uuid4(), tenant_id=uuid4(), token="t")


def test_SA06_rating_update_filters_on_the_user() -> None:
    client, who = _Client(), auth()
    SupabaseSelfRatingRepository(lambda: client, who).rate(uuid4(), LIMIT.id, 3)
    assert ("user_id", str(who.user_id)) in client.calls


def test_PM08_client_that_cannot_be_built_is_db_unavailable() -> None:
    def broken() -> Any:
        raise RuntimeError("bad SUPABASE_URL")

    with pytest.raises(DbUnavailableError):
        SupabaseSelfRatingRepository(broken, auth()).rate(uuid4(), LIMIT.id, 3)
