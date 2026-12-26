"""Asking for progress in the middle of a session on real Supabase
(specs/features/tutor/progress-mid-session.md · AC-20, AC-tenant · TM-11, SA-06).

Same setup as test_room_problems_db.py: a prep with one topic seeded with the service role, the
API reads and writes with the user's JWT, so RLS decides. The AI is the fake provider.
"""

from fastapi.testclient import TestClient
from supabase import Client

from app.ai.gateway import get_gateway
from app.main import app
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_room_problems_db import scripted_gateway, seed_prep_with_topic
from tests.unit.test_tutor_reply_stream_api import parse_sse

admin = room_db.admin
make_user = room_db.make_user
client = room_db.client

ASK = "ขอดูความคืบหน้า"


def test_TM11_SA06_the_card_row_is_saved_for_its_owner_only(
    admin: Client, make_user, client: TestClient
) -> None:
    # AC-20 · AC-tenant
    owner, other = make_user(), make_user()
    prep, _topic = seed_prep_with_topic(admin, owner)
    gateway = scripted_gateway()
    app.dependency_overrides[get_gateway] = lambda: gateway
    opened = parse_sse(client.post(f"/exam-preps/{prep}/sessions", headers=owner.headers).text)
    session_id = next(d for n, d in opened if n == "session")["session_id"]

    events = parse_sse(
        client.post(
            f"/sessions/{session_id}/messages", json={"text": ASK}, headers=owner.headers
        ).text
    )

    assert [n for n, _ in events] == ["progress_card", "token", "done"]
    card = next(d for n, d in events if n == "progress_card")
    history = client.get(f"/sessions/{session_id}/messages", headers=owner.headers).json()
    user, card_row, tutor = history[-3:]
    assert (user["role"], user["content"]) == ("user", ASK)
    assert (card_row["role"], card_row["content"], card_row["card"]) == ("card", None, card)
    assert tutor["role"] == "tutor"
    assert next(d for n, d in events if n == "done")["message_ids"] == [tutor["id"]]

    response = client.post(
        f"/sessions/{session_id}/messages", json={"text": ASK}, headers=other.headers
    )
    assert response.status_code == 404
    after = client.get(f"/sessions/{session_id}/messages", headers=owner.headers).json()
    assert len(after) == len(history)
