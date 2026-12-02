"""Fixes from the self-review of PR #185 (specs/features/planner/self-rating-stars.md §2.1, §2.2,
§2.6 · AC-config).

- A rating saved while the room records an answer is not lost: the write carries the
  `self_rated_at` it read, a newer one refuses it (0015), and the room reads again once.
- `planner.self_rating_check_from_stars` above `self_rating.max_stars` fails at startup.
- The rating update filters on the user too (defence in depth over RLS), and a client that cannot
  be built is a 503, not a 500.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.auth import AuthContext
from app.db.errors import DbUnavailableError
from app.db.room_problems import ProgressChangedError, get_problem_repository
from app.db.self_rating import SupabaseSelfRatingRepository
from app.domain.bkt import update_mastery
from app.main import app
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


@dataclass
class RatedWhileAnswering(RatedProblemRepo):
    """The learner rates the topic right after the room read the row. Like the database with
    0015, a practice write whose `self_rated_at` is not the stored one is refused."""

    refusals_left: int = 1
    saves: list[dict[str, Any]] = field(default_factory=list)

    def save_topic_progress(self, **fields: Any) -> None:
        self.saves.append(fields)
        stored = self.rows.get(fields["topic_id"], {}).get("self_rated_at")
        if self.refusals_left:
            # the PUT lands between the read and this write
            self.refusals_left -= 1
            stored = RATED_AT + timedelta(seconds=self.refusals_left)  # a new time each rating
            self.rows[fields["topic_id"]] |= {"self_rating": 5, "self_rated_at": stored}
        if fields.get("self_rated_at") != stored:
            raise ProgressChangedError
        super().save_topic_progress(**(self.rows[fields["topic_id"]] | fields))


RATED_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


@pytest.fixture
def rated_while_answering(signed_in: TestClient) -> RatedWhileAnswering:
    app.dependency_overrides[get_local_mode] = lambda: False
    problems = RatedWhileAnswering()
    app.dependency_overrides[get_problem_repository] = lambda: problems
    problems.rows[LIMIT.id] = rated_row(2, self_rated_at=None, self_rating=None)
    return problems


def answer(signed_in: TestClient, repo, fake, problems: RatedWhileAnswering) -> None:
    session = repo.add_session()
    problems.problems.append(factor_problem(session.id))
    script(fake, **RIGHT_ROUND, generate_problem=[generated()])
    room_api.send(signed_in, session.id, "x^2-49 = (x-7)(x+7)")


def test_PM08_a_rating_saved_during_an_answer_is_the_start_of_that_step(
    signed_in: TestClient, repo, fake, rated_while_answering: RatedWhileAnswering
) -> None:
    # 0015 · Junior 2026-12-01 (1+2): the refused write reads again and starts from the rating
    problems = rated_while_answering
    answer(signed_in, repo, fake, problems)

    assert [s["self_rated_at"] for s in problems.saves] == [None, RATED_AT]
    row = problems.rows[LIMIT.id]
    start = CFG.self_rating.mastery_by_star[5]
    assert row["mastery"] == pytest.approx(update_mastery(start, True, CFG.bkt))
    assert row["self_rated_at"] == RATED_AT


def test_PM08_a_second_change_gives_up_without_breaking_the_room(
    signed_in: TestClient, repo, fake, rated_while_answering: RatedWhileAnswering
) -> None:
    problems = rated_while_answering
    problems.refusals_left = 2  # rated again during the second try

    answer(signed_in, repo, fake, problems)

    assert len(problems.saves) == 2
    assert problems.rows[LIMIT.id]["mastery"] == pytest.approx(CFG.bkt.p_init)  # not written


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
