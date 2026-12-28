"""The tutor's offer to end the session on real Supabase
(specs/features/tutor/session-end-offer.md · AC-tenant · TM-12, SA-06).

Same setup as test_room_answers_db.py: the API reads and writes with the user's JWT, so RLS
decides. The prep's `daily_minutes` and the start of the session are set with the service role,
so the time is up at the first answer. The AI is the fake provider.
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from supabase import Client

from app.ai.gateway import get_gateway
from app.main import app
from app.settings import get_settings
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_room_answers_db import LINES, scripted_gateway
from tests.integration.test_room_problems_db import seed_prep_with_topic
from tests.unit.test_tutor_reply_stream_api import parse_sse

admin = room_db.admin
make_user = room_db.make_user
client = room_db.client


def test_TM12_SA06_the_offer_is_saved_for_its_owner_only(
    admin: Client, make_user, client: TestClient
) -> None:
    owner, other = make_user(), make_user()
    prep, _topic = seed_prep_with_topic(admin, owner)
    gateway = scripted_gateway()
    app.dependency_overrides[get_gateway] = lambda: gateway
    opened = parse_sse(client.post(f"/exam-preps/{prep}/sessions", headers=owner.headers).text)
    session_id = next(d for n, d in opened if n == "session")["session_id"]
    admin.table("exam_preps").update({"daily_minutes": 1}).eq("id", prep).execute()
    started = datetime.now(UTC) - timedelta(minutes=3)
    admin.table("tutor_sessions").update({"started_at": started.isoformat()}).eq(
        "id", session_id
    ).execute()

    events = parse_sse(
        client.post(
            f"/sessions/{session_id}/messages",
            json={"text": " ".join(LINES)},
            headers=owner.headers,
        ).text
    )

    offer = get_settings().messages.room.end_offer_time
    assert next(d for n, d in events if n == "verdict")["verdict"] == "correct"
    assert offer in "".join(d["text"] for n, d in events if n == "token")
    history = client.get(f"/sessions/{session_id}/messages", headers=owner.headers).json()
    assert [m["role"] for m in history if m["content"] == offer] == ["tutor"]
    # not forced: the session is still the open one
    active = client.get(f"/exam-preps/{prep}/sessions/active", headers=owner.headers)
    assert active.json()["session_id"] == session_id

    response = client.get(f"/sessions/{session_id}/messages", headers=other.headers)
    assert response.status_code == 404
