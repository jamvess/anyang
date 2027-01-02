"""The sheet reaches the tutor on real Supabase (specs/features/tutor/sheet-method.md · AC-2,
AC-tenant · SM-11, SA-06).

Users from the admin API (deleted afterwards); the room reads with the owner's JWT, so RLS
decides which chunks the tutor sees. A and B are in different tenants. The AI is the fake.
"""

import json
from collections.abc import Callable
from typing import Any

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
from tests.unit.test_room_problems_api import block
from tests.unit.test_tutor_reply_stream_api import parse_sse

admin = room_db.admin
make_user = room_db.make_user
client = room_db.client

QUESTION = "ทำไมต้องแยกตัวประกอบก่อน"
MINE = "ลิมิต 0/0 ให้แยกตัวประกอบ แล้วตัดตัวร่วม"
SECRET = "ความลับในชีทของ B"


def topic_with_sheet(admin: Client, user: User, prep: str, name: str, text: str) -> str:
    """A topic whose file has one chunk, on the page the topic comes from."""
    tenant = {"tenant_id": user.tenant_id}
    topic = _insert(
        admin,
        "topics",
        {
            **tenant,
            "exam_prep_id": prep,
            "name": name,
            "order_index": 1,
            "importance": 3,
            "status": "confirmed",
        },
    )
    material = _insert(
        admin,
        "materials",
        {**tenant, "exam_prep_id": prep, "storage_path": "sheet.pdf", "file_name": "sheet.pdf"},
    )
    pages = {"material_id": material, "page_from": 1, "page_to": 1}
    _insert(admin, "topic_sources", {**tenant, "topic_id": topic, **pages})
    _insert(admin, "chunks", {**tenant, **pages, "text": text, "content_hash": name})
    return topic


@pytest.fixture
def world(admin: Client, make_user: Callable[[], User]) -> dict[str, Any]:
    """Each user's prep has a topic with a sheet; A's open session has no problem."""
    a, b = make_user(), make_user()
    prep, other = _prep(admin, a), _prep(admin, b)
    return {
        "a": a,
        "mine": topic_with_sheet(admin, a, prep, "ลิมิต", MINE),
        "theirs": topic_with_sheet(admin, b, other, "ของ B", SECRET),
        "session": _session(admin, a, prep),
    }


@pytest.fixture
def model() -> FakeProvider:
    fake = FakeProvider(
        {"route_intent": [json.dumps({"intent": "other"})], "tutor_reply": ["เพราะตัดตัวร่วมได้"]}
    )
    settings = get_settings()
    gateway = Gateway(config=settings.ai, prompts_dir=settings.env.prompts_dir, provider=fake)
    app.dependency_overrides[get_gateway] = lambda: gateway
    return fake


def ask(client: TestClient, world: dict[str, Any], model: FakeProvider) -> Any:
    """A asks in the session; the `tutor_reply` request."""
    response = client.post(
        f"/sessions/{world['session']}/messages",
        json={"text": QUESTION},
        headers=world["a"].headers,
    )
    assert parse_sse(response.text)[-1][0] == "done"
    [request] = [r for r in model.requests if r.purpose == "tutor_reply"]
    return request


def test_SM11_the_topic_of_the_session_gives_the_sheet(
    world: dict[str, Any], admin: Client, client: TestClient, model: FakeProvider
) -> None:
    # AC-2
    admin.table("tutor_sessions").update({"current_topic_id": world["mine"]}).eq(
        "id", world["session"]
    ).execute()

    request = ask(client, world, model)

    assert (block(request, "source_text"), block(request, "topic_source")) == (MINE, "sheet")
    assert block(request, "topics") == "ลิมิต"


def test_SM11_a_new_session_has_no_topic_yet(
    world: dict[str, Any], client: TestClient, model: FakeProvider
) -> None:
    # AC-3: current_topic_id is null
    request = ask(client, world, model)

    assert (block(request, "source_text"), block(request, "topic_source")) == ("none", "unknown")
    assert SECRET not in request.prompt


def test_SA06_the_sheet_of_another_tenant_is_not_readable(world: dict[str, Any]) -> None:
    # AC-tenant
    db = user_client(world["a"])

    sources = db.table("topic_sources").select("topic_id").execute().data
    chunks = db.table("chunks").select("text").execute().data

    assert [row["topic_id"] for row in sources] == [world["mine"]]
    assert [row["text"] for row in chunks] == [MINE]
