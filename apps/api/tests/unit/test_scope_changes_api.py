"""GET /exam-preps/{id}/scope/changes with a token (specs/features/scope/scope-edit-chat.md §2.8 ·
api.md `ScopeChange` · AC-27, AC-28).

No network. Which rows count (after `confirmed_at` of the active version) is the repository's
query; its rules run against Postgres in tests/integration/test_scope_edit_db.py (AC-26, AC-29).

Interfaces these tests expect, besides those of test_scope_chat_api.py, in
`app/db/scope_edit.py`:
- `ScopeEditRepository.list_changes(prep_id) -> list[ChangeRow]`: the rows after the last
  confirm (all of them if never confirmed), oldest first
- `ChangeRow(id, topic_id, topic_name, op, before, after, reason, actor, created_at)`;
  `topic_id` may be None, `topic_name` is the topic's name now
"""

import uuid
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db.exam_preps import DbUnavailableError
from app.db.scope_edit import ChangeRow, get_scope_edit_repository
from app.main import app
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_room_sessions_api import NOW
from tests.unit.test_scope_chat_api import LIMIT, PREP_ID, FakeScopeEditRepo, facts

client = room_api.client
fake = room_api.fake
repo = room_api.repo
signed_in = room_api.signed_in

CHANGES = f"/exam-preps/{PREP_ID}/scope/changes"


def row(minutes: int, **change: Any) -> ChangeRow:
    base = {
        "id": uuid.uuid4(),
        "topic_id": LIMIT.id,
        "topic_name": "ลิมิตและความต่อเนื่อง",
        "op": "rename",
        "before": {"name": "ลิมิต"},
        "after": {"name": "ลิมิตและความต่อเนื่อง"},
        "reason": None,
        "actor": "user",
        "created_at": NOW + timedelta(minutes=minutes),
    }
    return ChangeRow(**(base | change))


class ChangesRepo(FakeScopeEditRepo):
    rows: list[ChangeRow]

    def list_changes(self, prep_id: uuid.UUID) -> list[ChangeRow]:
        if self.down:
            raise DbUnavailableError("select scope_changes")
        return self.rows


@pytest.fixture
def changes(signed_in: TestClient) -> ChangesRepo:
    fake_repo = ChangesRepo()
    fake_repo.rows = []
    app.dependency_overrides[get_scope_edit_repository] = lambda: fake_repo
    return fake_repo


def test_SM08_change_log_rows_in_order_with_the_current_name(signed_in, changes) -> None:
    # AC-27
    changes.rows = [
        row(1),
        row(
            2,
            op="set_importance",
            before={"importance": 1},
            after={"importance": 3},
            reason="อาจารย์เน้นมาก",
        ),
    ]
    response = signed_in.get(CHANGES)
    assert response.status_code == 200
    body = response.json()
    assert [r["op"] for r in body] == ["rename", "set_importance"]
    assert body[0]["topic_name"] == "ลิมิตและความต่อเนื่อง"
    assert body[1] | {"id": None, "created_at": None} == {
        "id": None,
        "topic_id": str(LIMIT.id),
        "topic_name": "ลิมิตและความต่อเนื่อง",
        "op": "set_importance",
        "before": {"importance": 1},
        "after": {"importance": 3},
        "reason": "อาจารย์เน้นมาก",
        "actor": "user",
        "created_at": None,
    }


def test_SM08_rows_without_a_topic_are_not_sent(signed_in, changes) -> None:
    # AC-27
    changes.rows = [row(1, topic_id=None), row(2)]
    assert len(signed_in.get(CHANGES).json()) == 1


def test_SM08_no_change_is_an_empty_list(signed_in, changes) -> None:
    # AC-29 (unit part): after confirming, the repository finds no row
    assert signed_in.get(CHANGES).json() == []


@pytest.mark.parametrize(
    ("setup", "status", "code"),
    [
        ("missing", 404, "not_found"),
        ("not_ready", 409, "scope_not_ready"),
        ("down", 503, "db_unavailable"),
    ],
)
def test_SM08_change_log_errors(signed_in, changes, setup, status, code) -> None:
    # AC-28
    if setup == "missing":
        changes.preps.clear()
    elif setup == "not_ready":
        changes.preps[PREP_ID] = facts(topics=[])
    else:
        changes.down = True
    response = signed_in.get(CHANGES)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
