"""Migration 0015 on real Supabase: the times of topic_progress come from the database, and a
practice write cannot swallow a rating saved after its read (self-rating-stars.md §2.2 · PM-08 ·
Junior 2026-12-01, option 1+2).

The machine that runs these tests is behind the database clock (0.6-0.8 s on 2026-12-01), so a
time sent by the client must never be what is stored. The user writes with their own JWT.
"""

import pytest
from postgrest.exceptions import APIError
from supabase import Client

from app.settings import get_settings
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_room_problems_db import seed_prep_with_topic, user_client
from tests.integration.test_self_rating_db import progress_row

admin = room_db.admin
make_user = room_db.make_user

CFG = get_settings().learning
OLD = "2000-01-01T00:00:00+00:00"


def practice(
    user, prep: str, topic: str, attempts: int, rated_at: str | None, rating: int | None = None
) -> dict:
    """A practice write as the room sends it: with the rating and its time it read."""
    return {
        "tenant_id": user.tenant_id,
        "user_id": user.user_id,
        "exam_prep_id": prep,
        "topic_id": topic,
        "mastery": 0.5,
        "level": "weak",
        "attempts_n": attempts,
        "correct_n": 0,
        "d_max": 0,
        "last_seen_at": OLD,
        "self_rating": rating,
        "self_rated_at": rated_at,
    }


def rate(user, topic: str, stars: int) -> None:
    user_client(user).table("topic_progress").update(
        {"self_rating": stars, "self_rated_at": OLD}
    ).eq("topic_id", topic).execute()


def test_PM08_times_written_by_a_user_are_the_databases(admin: Client, make_user) -> None:
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    mine = user_client(owner).table("topic_progress")

    mine.upsert(practice(owner, prep, topic, 1, None), on_conflict="user_id,topic_id").execute()
    first = progress_row(owner, topic)
    assert first is not None and first["last_seen_at"] > "2026"

    rate(owner, topic, 4)
    rated = progress_row(owner, topic)
    assert rated is not None and rated["self_rated_at"] > "2026"
    assert rated["last_seen_at"] == first["last_seen_at"]  # a rating is not an attempt


def test_PM08_a_practice_write_from_before_a_rating_is_refused(admin: Client, make_user) -> None:
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    mine = user_client(owner).table("topic_progress")
    mine.upsert(practice(owner, prep, topic, 1, None), on_conflict="user_id,topic_id").execute()
    read = progress_row(owner, topic)  # the room's read: no rating yet
    assert read is not None
    rate(owner, topic, 5)  # the PUT lands after the read

    with pytest.raises(APIError) as refused:
        mine.upsert(
            practice(owner, prep, topic, 2, read["self_rated_at"]), on_conflict="user_id,topic_id"
        ).execute()

    assert refused.value.code == "PT409", refused.value
    after = progress_row(owner, topic)
    assert after is not None and (after["attempts_n"], after["self_rating"]) == (1, 5)

    # read again: the write that carries the new rating time goes through
    mine.upsert(
        practice(owner, prep, topic, 2, after["self_rated_at"], after["self_rating"]),
        on_conflict="user_id,topic_id",
    ).execute()
    final = progress_row(owner, topic)
    assert final is not None and final["attempts_n"] == 2
    assert final["self_rated_at"] == after["self_rated_at"]  # the practice write keeps it
    assert final["last_seen_at"] > final["self_rated_at"]  # no longer pending


def test_PM08_a_practice_insert_racing_a_rating_insert_is_refused(admin: Client, make_user) -> None:
    # no row yet: the rating inserts its starting row first, the room's upsert then conflicts
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    mine = user_client(owner).table("topic_progress")
    start = practice(owner, prep, topic, 0, OLD) | {"self_rating": 3, "mastery": CFG.bkt.p_init}
    mine.insert(start | {"last_seen_at": None}).execute()

    with pytest.raises(APIError) as refused:
        mine.upsert(practice(owner, prep, topic, 1, None), on_conflict="user_id,topic_id").execute()

    assert refused.value.code == "PT409", refused.value
