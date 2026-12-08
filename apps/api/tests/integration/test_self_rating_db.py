"""Self-rating on real Supabase, for its user only
(specs/features/planner/self-rating-stars.md §2.1, §5 · AC-12 to AC-16, AC-db, AC-tenant,
AC-18 · needs migration 0012).

Same setup as test_topic_progress_db.py (#135): the prep and its topic are seeded with the
service role; the API reads and writes with the user's JWT, so RLS decides.
"""

import time

import pytest
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError
from supabase import Client

from app.settings import get_settings
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_room_problems_db import seed_prep_with_topic, user_client
from tests.unit.test_tutor_reply_stream_api import parse_sse

admin = room_db.admin
make_user = room_db.make_user
client = room_db.client

CFG = get_settings().learning


def url(prep: str, topic: str) -> str:
    return f"/exam-preps/{prep}/topics/{topic}/self-rating"


def progress_row(user, topic: str) -> dict | None:
    rows = user_client(user).table("topic_progress").select("*").eq("topic_id", topic).execute()
    return rows.data[0] if rows.data else None


def test_PM08_self_rating_creates_progress_row(admin: Client, make_user, client: TestClient):
    # AC-12
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)

    response = client.put(url(prep, topic), json={"stars": 2}, headers=owner.headers)

    assert response.status_code == 200, response.text
    assert response.json()["mastery_stars"] == 2
    row = progress_row(owner, topic)
    assert row is not None
    assert row["mastery"] == pytest.approx(CFG.bkt.p_init)
    assert (row["level"], row["attempts_n"], row["self_rating"]) == ("not_started", 0, 2)
    assert row["self_rated_at"] is not None
    assert row["self_checked_at"] is None
    assert (row["tenant_id"], row["user_id"], row["exam_prep_id"]) == (
        owner.tenant_id,
        owner.user_id,
        prep,
    )


def test_PM08_self_rating_keeps_mastery_and_clears_check(
    admin: Client, make_user, client: TestClient
):
    # AC-13: only the rating columns change; a passed check is cleared
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    admin.table("topic_progress").insert(
        {
            "tenant_id": owner.tenant_id,
            "user_id": owner.user_id,
            "exam_prep_id": prep,
            "topic_id": topic,
            "mastery": 0.6,
            "level": "developing",
            "attempts_n": 4,
            "correct_n": 3,
            "d_max": 2,
            "self_rating": 5,
            "self_rated_at": "2026-11-01T00:00:00Z",
            "self_checked_at": "2026-11-02T00:00:00Z",
            "last_seen_at": "2026-11-02T00:00:00Z",
        }
    ).execute()

    response = client.put(url(prep, topic), json={"stars": 4}, headers=owner.headers)

    assert response.status_code == 200, response.text
    row = progress_row(owner, topic)
    assert row is not None
    assert row["mastery"] == pytest.approx(0.6)
    assert (row["level"], row["attempts_n"], row["d_max"]) == ("developing", 4, 2)
    assert row["self_rating"] == 4
    assert row["self_checked_at"] is None
    assert row["self_rated_at"] > "2026-11-02"


def test_PM08_latest_self_rating_wins(admin: Client, make_user, client: TestClient):
    # AC-14
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)

    client.put(url(prep, topic), json={"stars": 5}, headers=owner.headers)
    first = progress_row(owner, topic)
    time.sleep(0.01)
    client.put(url(prep, topic), json={"stars": 1}, headers=owner.headers)
    second = progress_row(owner, topic)

    assert first is not None and second is not None
    assert second["self_rating"] == 1
    assert second["self_rated_at"] > first["self_rated_at"]


def test_PM08_self_rating_not_found_and_excluded(admin: Client, make_user, client: TestClient):
    # AC-16
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    other_prep, _ = seed_prep_with_topic(admin, owner)
    missing = "00000000-0000-0000-0000-000000000000"

    for path in (url(other_prep, topic), url(missing, topic), url(prep, missing)):
        response = client.put(path, json={"stars": 3}, headers=owner.headers)
        assert response.status_code == 404, path
        assert response.json()["error"]["code"] == "not_found"

    admin.table("topics").update({"status": "excluded"}).eq("id", topic).execute()
    response = client.put(url(prep, topic), json={"stars": 3}, headers=owner.headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "topic_excluded"
    assert progress_row(owner, topic) is None


def test_PM08_self_rating_db_checks(admin: Client, make_user):
    # AC-db: the range and "rating and time together" are checks of 0012
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    base = {
        "tenant_id": owner.tenant_id,
        "user_id": owner.user_id,
        "exam_prep_id": prep,
        "topic_id": topic,
        "mastery": CFG.bkt.p_init,
    }
    for bad in (
        {"self_rating": 0, "self_rated_at": "2026-12-01T00:00:00Z"},
        {"self_rating": CFG.self_rating.max_stars + 1, "self_rated_at": "2026-12-01T00:00:00Z"},
        {"self_rating": 3, "self_rated_at": None},
        {"self_rating": None, "self_rated_at": "2026-12-01T00:00:00Z"},
    ):
        with pytest.raises(APIError):
            admin.table("topic_progress").insert(base | bad).execute()


def test_SA06_self_rating_isolated_between_tenants(admin: Client, make_user, client: TestClient):
    # AC-tenant
    owner, other = make_user(), make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    client.put(url(prep, topic), json={"stars": 4}, headers=owner.headers)

    assert user_client(other).table("topic_progress").select("*").execute().data == []
    response = client.put(url(prep, topic), json={"stars": 1}, headers=other.headers)
    assert response.status_code == 404
    row = progress_row(owner, topic)
    assert row is not None
    assert row["self_rating"] == 4


def test_TM15_card_from_the_database_shows_the_rating(admin: Client, make_user, client: TestClient):
    # AC-18, AC-19 on the database: one topic (signal_r 1.0, importance 3) rated 4
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    client.put(url(prep, topic), json={"stars": 4}, headers=owner.headers)

    opened = parse_sse(client.post(f"/exam-preps/{prep}/sessions", headers=owner.headers).text)

    card = next(d for n, d in opened if n == "progress_card")
    [row] = card["topics"]
    assert "stars" not in row
    assert (row["mastery_stars"], row["importance"]) == (4, 3)
    assert card["self_readiness"] == pytest.approx(CFG.self_rating.mastery_by_star[4])
    assert card["readiness"] == 0.0
