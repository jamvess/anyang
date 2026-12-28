"""Every message of a long session is read, past the row cap of one select
(specs/features/tutor/session-end-offer.md §2.4 item 2 · TM-12, TM-13 · self-review of PR #216).

A fake Supabase client that answers at most `MESSAGES_PAGE` rows, like the API (`max_rows`)."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.db.room import MESSAGES_PAGE, SupabaseRoomRepository

START = datetime(2026, 11, 11, 5, 0, tzinfo=UTC)


class Messages:
    """The one query `list_messages` makes; counts the requests."""

    def __init__(self, count: int) -> None:
        self.rows = [
            {
                "id": str(uuid.uuid4()),
                "role": "tutor",
                "content": str(n),
                "card": None,
                "input_mode": None,
                "attachment_path": None,
                "attachment_name": None,
                "intent": None,
                "created_at": (START + timedelta(seconds=n)).isoformat(),
            }
            for n in range(count)
        ]
        self.requests = 0
        self.window = (0, MESSAGES_PAGE - 1)

    def table(self, name: str) -> "Messages":
        assert name == "messages"
        self.window = (0, MESSAGES_PAGE - 1)
        return self

    def select(self, *_: Any) -> "Messages":
        return self

    def eq(self, *_: Any) -> "Messages":
        return self

    def order(self, *_: Any) -> "Messages":
        return self

    def range(self, first: int, last: int) -> "Messages":
        self.window = (first, last)
        return self

    def execute(self) -> SimpleNamespace:
        self.requests += 1
        first, last = self.window
        return SimpleNamespace(data=self.rows[first : last + 1][:MESSAGES_PAGE])


@pytest.mark.parametrize(
    ("count", "requests"),
    [(0, 1), (MESSAGES_PAGE - 1, 1), (MESSAGES_PAGE, 2), (2 * MESSAGES_PAGE + 1, 3)],
)
def test_TM12_TM13_every_message_is_read_oldest_first(count: int, requests: int):
    client = Messages(count)
    found = SupabaseRoomRepository(lambda: client).list_messages(uuid.uuid4())  # type: ignore[arg-type,return-value]

    assert [m.content for m in found] == [str(n) for n in range(count)]
    assert client.requests == requests


def test_TM12_a_page_is_not_above_the_row_cap_of_the_api():
    config = Path(__file__).parents[4] / "supabase" / "config.toml"
    line = next(x for x in config.read_text("utf-8").splitlines() if x.startswith("max_rows"))
    assert int(line.split("=")[1]) >= MESSAGES_PAGE
