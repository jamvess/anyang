"""A question outside the scope on real Supabase (specs/features/tutor/off-scope-question.md ·
AC-15, AC-tenant · SM-10, SA-06).

Users from the admin API (deleted afterwards); the room answers with the owner's JWT, so RLS
decides which topics the router sees. A and B are in different tenants. The AI is the fake.
"""

import json
import re
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from supabase import Client

from app.ai.gateway import Gateway, get_gateway
from app.ai.providers.fake import FakeProvider
from app.main import app
from app.settings import get_settings
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _insert, _prep, _session
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User
from tests.unit.test_tutor_reply_stream_api import parse_sse

admin = room_db.admin
make_user = room_db.make_user
client = room_db.client

OUTSIDE = "matrix คูณกันยังไง"
SHORT = "เอาแถวคูณหลักแล้วบวกกัน"


def add_topic(admin: Client, user: User, prep: str, order: int, name: str, status: str) -> None:
    _insert(
        admin,
        "topics",
        {
            "tenant_id": user.tenant_id,
            "exam_prep_id": prep,
            "name": name,
            "order_index": order,
            "importance": 3,
            "status": status,
        },
    )


@pytest.fixture
def world(admin: Client, make_user: Callable[[], User]) -> dict[str, Any]:
    """A's prep with a topic in the scope and an excluded one; B's own topic; A's open session
    without a problem."""
    a, b = make_user(), make_user()
    prep = _prep(admin, a)
    add_topic(admin, a, prep, 1, "ลิมิต", "confirmed")
    add_topic(admin, a, prep, 2, "เมทริกซ์", "excluded")
    add_topic(admin, b, _prep(admin, b), 1, "ความลับของ B", "confirmed")
    return {"a": a, "b": b, "session": _session(admin, a, prep)}


def off_scope_model() -> FakeProvider:
    fake = FakeProvider(
        {"route_intent": [json.dumps({"intent": "off_scope"})], "off_scope_reply": [SHORT]}
    )
    settings = get_settings()
    gateway = Gateway(config=settings.ai, prompts_dir=settings.env.prompts_dir, provider=fake)
    app.dependency_overrides[get_gateway] = lambda: gateway
    return fake


def test_SM10_SA06_the_reply_and_the_intent_are_saved_from_the_callers_own_scope(
    world: dict[str, Any], client: TestClient
) -> None:
    # AC-15, AC-tenant
    fake, a = off_scope_model(), world["a"]

    response = client.post(
        f"/sessions/{world['session']}/messages", json={"text": OUTSIDE}, headers=a.headers
    )

    events = parse_sse(response.text)
    expected = f"{SHORT}\n\n{get_settings().messages.room.off_scope_chat}"
    assert "".join(d["text"] for n, d in events if n == "token") == expected
    prompt = next(r.prompt for r in fake.requests if r.purpose == "route_intent")
    topics = re.search(r'<document name="topics">\n(.*?)\n</document>', prompt, re.DOTALL)
    excluded = re.search(
        r'<document name="excluded_topics">\n(.*?)\n</document>', prompt, re.DOTALL
    )
    assert topics and topics.group(1) == "ลิมิต"
    assert excluded and excluded.group(1) == "เมทริกซ์"
    assert "ความลับของ B" not in prompt
    rows = (
        user_client(a)
        .table("messages")
        .select("role,content,intent")
        .eq("session_id", world["session"])
        .order("created_at")
        .execute()
        .data
    )
    assert [(r["role"], r["content"], r["intent"]) for r in rows] == [
        ("user", OUTSIDE, "off_scope"),
        ("tutor", expected, None),
    ]


def test_SA06_another_tenant_cannot_ask_in_the_session(
    world: dict[str, Any], client: TestClient, admin: Client
) -> None:
    # AC-tenant
    fake = off_scope_model()

    response = client.post(
        f"/sessions/{UUID(world['session'])}/messages",
        json={"text": OUTSIDE},
        headers=world["b"].headers,
    )

    assert response.status_code == 404
    assert fake.requests == []
    rows = admin.table("messages").select("id").eq("session_id", world["session"]).execute().data
    assert rows == []
