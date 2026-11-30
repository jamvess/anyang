"""Fixes from the self-review of #183 (specs/features/planner/planner-db.md §2.5 item 2, §2.6
item 4): a naive `now` is refused, and `save_topic_stage` survives a row created between its
update and its insert."""

import uuid
from datetime import datetime
from typing import Any

import pytest
from postgrest.exceptions import APIError

from app.db.errors import DbUnavailableError
from app.db.planner import SupabasePlannerRepository, today_start


class _Query:
    def __init__(self, client: "_Client", op: str) -> None:
        self._client, self._op = client, op

    def eq(self, *_: Any) -> "_Query":
        return self

    def execute(self) -> Any:
        result = self._client.script[self._op].pop(0)
        self._client.calls.append(self._op)
        if isinstance(result, Exception):
            raise result

        class _Response:
            data = result

        return _Response()


class _Client:
    """`topic_progress` only: each `update` / `insert` takes the next scripted result."""

    def __init__(self, **script: list[Any]) -> None:
        self.script = script
        self.calls: list[str] = []

    def table(self, _name: str) -> "_Client":
        return self

    def update(self, _changes: Any) -> _Query:
        return _Query(self, "update")

    def insert(self, _row: Any) -> _Query:
        return _Query(self, "insert")


def _repo(client: _Client) -> SupabasePlannerRepository:
    return SupabasePlannerRepository(
        lambda: client,  # type: ignore[arg-type,return-value]
        tenant_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        p_init=0.1,
    )


def _save(repo: SupabasePlannerRepository) -> None:
    repo.save_topic_stage(
        exam_prep_id=uuid.uuid4(),
        topic_id=uuid.uuid4(),
        stage="probe",
        fail_streak=0,
        park_reason=None,
    )


def _error(code: str) -> APIError:
    return APIError({"code": code, "message": "x", "details": None, "hint": None})


def test_TM19_a_naive_now_is_refused() -> None:
    with pytest.raises(ValueError):
        today_start(datetime(2026, 12, 1, 10, 0))


def test_TM19_skill_counts_with_a_naive_now_is_a_caller_bug_not_db_down() -> None:
    with pytest.raises(ValueError):
        _repo(_Client()).skill_counts(uuid.uuid4(), datetime(2026, 12, 1, 10, 0))


def test_TM04_a_row_created_between_update_and_insert_is_updated_again() -> None:
    client = _Client(update=[[], [{"stage": "probe"}]], insert=[_error("23505")])

    _save(_repo(client))

    assert client.calls == ["update", "insert", "update"]


@pytest.mark.parametrize(
    ("script", "case"),
    [
        ({"update": [[], []], "insert": [_error("23505")]}, "row gone again"),
        ({"update": [[]], "insert": [_error("42501")]}, "another error"),
    ],
    ids=["row-gone-again", "another-error"],
)
def test_TM04_other_insert_failures_are_db_unavailable(script: dict[str, Any], case: str) -> None:
    with pytest.raises(DbUnavailableError):
        _save(_repo(_Client(**script)))
