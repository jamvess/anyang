"""Persona and profile saved through the API against real Supabase
(specs/features/platform/persona-profile-db.md).

Users, tokens and the client work as in test_profile_db.py: the app checks real tokens
(AUTH_REQUIRED=true) and writes through the user's JWT, so RLS decides. The service role only
reads rows back and sets up rows the API cannot make.
"""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError
from supabase import Client, ClientOptions, create_client

from tests.integration.test_profile_db import (  # noqa: F401 (admin, client, make_user: fixtures)
    _ANON_KEY,
    _NO_SESSION,
    _URL,
    User,
    admin,
    client,
    make_user,
    profile_row,
)
from tests.unit.test_persona_api_contract import buddy_params, profile_body, tutor_params
from tests.unit.test_tutor_reply_stream_api import parse_sse

TUTOR = "/me/tutor-profile"
BUDDY = "/me/buddy-profile"
PROFILE = "/me/profile"
NO_BUDDY = {"enabled": False, "params": None, "description": None}


def put(client: TestClient, user: User, path: str, body: dict[str, Any]) -> dict[str, Any]:  # noqa: F811
    response = client.put(path, json=body, headers=user.headers)
    assert response.status_code == 200, response.text
    assert "x-stub" not in response.headers
    return response.json()


def get(client: TestClient, user: User, path: str) -> dict[str, Any]:  # noqa: F811
    response = client.get(path, headers=user.headers)
    assert response.status_code == 200, response.text
    assert "x-stub" not in response.headers
    return response.json()


def rows_of(admin: Client, table: str, user: User) -> list[dict[str, Any]]:  # noqa: F811
    query = admin.table(table).select("*").eq("user_id", user.user_id)
    return query.order("version").order("created_at").execute().data


def tutor_body(description: str | None = None, **change: Any) -> dict[str, Any]:
    return {"params": tutor_params(**change), "description": description}


def buddy_body(**change: Any) -> dict[str, Any]:
    return {"enabled": True, "params": buddy_params(**change), "description": None}


# --- the tutor ----------------------------------------------------------------------------


def test_UM03_UM09_tutor_versions_are_rows(
    client: TestClient,  # noqa: F811
    admin: Client,  # noqa: F811
    make_user: Callable[[], User],  # noqa: F811
) -> None:
    """AC-1 to AC-5: 404, then version 1, then a second row; the first is not changed."""
    a = make_user()
    assert client.get(TUTOR, headers=a.headers).status_code == 404

    first = put(client, a, TUTOR, tutor_body("อยากได้พี่ใจดี", name="พี่ตาล"))
    first_row = rows_of(admin, "tutor_profiles", a)[0]
    second = put(client, a, TUTOR, tutor_body(name="พี่ฟ้า"))

    assert (first["version"], second["version"]) == (1, 2)
    assert get(client, a, TUTOR) == second
    rows = rows_of(admin, "tutor_profiles", a)
    assert rows[0] == first_row
    assert [(r["tenant_id"], r["version"], r["description_raw"]) for r in rows] == [
        (a.tenant_id, 1, "อยากได้พี่ใจดี"),
        (a.tenant_id, 2, None),
    ]
    assert rows[1]["params"] == tutor_params(name="พี่ฟ้า")


def test_UM09_the_newest_row_wins_a_tie_on_version(
    client: TestClient,  # noqa: F811
    admin: Client,  # noqa: F811
    make_user: Callable[[], User],  # noqa: F811
) -> None:
    """AC-6: two saves at the same moment can share a version."""
    a = make_user()
    owner = {"tenant_id": a.tenant_id, "user_id": a.user_id, "version": 1}
    for name, at in [("พี่ใหม่", "2026-12-28T10:00:01Z"), ("พี่เก่า", "2026-12-28T10:00:00Z")]:
        row = {**owner, "params": tutor_params(name=name), "created_at": at}
        admin.table("tutor_profiles").insert(row).execute()

    assert get(client, a, TUTOR)["params"]["name"] == "พี่ใหม่"
    assert put(client, a, TUTOR, tutor_body())["version"] == 2


# --- the buddy ----------------------------------------------------------------------------


def test_UM04_buddy_on_off_and_none(
    client: TestClient,  # noqa: F811
    admin: Client,  # noqa: F811
    make_user: Callable[[], User],  # noqa: F811
) -> None:
    """AC-7 to AC-11."""
    a = make_user()
    assert client.get(BUDDY, headers=a.headers).status_code == 404

    put(client, a, BUDDY, buddy_body())
    assert get(client, a, BUDDY) == {**buddy_body(), "version": 1}
    put(client, a, BUDDY, {**buddy_body(), "enabled": False})
    assert get(client, a, BUDDY) == {**buddy_body(), "enabled": False, "version": 2}
    put(client, a, BUDDY, NO_BUDDY)
    assert get(client, a, BUDDY) == {**NO_BUDDY, "version": 3}

    rows = rows_of(admin, "buddy_profiles", a)
    assert [(r["enabled"], r["params"]) for r in rows] == [
        (True, buddy_params()),
        (False, buddy_params()),
        (False, {}),
    ]


# --- the profile and setup_step -----------------------------------------------------------


def test_UM08_setup_goes_from_crew_to_done(
    client: TestClient,  # noqa: F811
    admin: Client,  # noqa: F811
    make_user: Callable[[], User],  # noqa: F811
) -> None:
    """AC-12, AC-13, AC-14: every step through the API; "no buddy" counts as chosen."""
    a = make_user()
    steps = [get(client, a, PROFILE)["setup_step"]]
    put(client, a, TUTOR, tutor_body())
    steps.append(get(client, a, PROFILE)["setup_step"])
    put(client, a, BUDDY, NO_BUDDY)
    steps.append(get(client, a, PROFILE)["setup_step"])
    saved = put(client, a, PROFILE, profile_body(nickname="ปาล์ม", auto_read=True))
    steps.append(saved["setup_step"])

    assert steps == ["crew", "crew", "profile", "done"]
    assert get(client, a, PROFILE) == saved
    assert saved["auto_read"] is False
    row = profile_row(admin, a)
    assert (row["nickname"], row["education_level"], row["explain_language"]) == (
        "ปาล์ม",
        "university",
        "th_en",
    )


def test_UM08_put_without_a_profile_row_is_404(
    client: TestClient,  # noqa: F811
    admin: Client,  # noqa: F811
    make_user: Callable[[], User],  # noqa: F811
) -> None:
    """AC-15."""
    a = make_user()
    admin.table("profiles").delete().eq("user_id", a.user_id).execute()

    response = client.put(PROFILE, json=profile_body(), headers=a.headers)

    assert response.status_code == 404, response.text
    assert profile_row(admin, a) is None


# --- the room (AC-16) ---------------------------------------------------------------------


def test_TM13_the_room_shows_the_saved_crew(
    client: TestClient,  # noqa: F811
    make_user: Callable[[], User],  # noqa: F811
) -> None:
    """AC-16: the names of an open session follow the latest rows."""
    a = make_user()
    put(client, a, TUTOR, tutor_body(name="พี่ฟ้า"))
    put(client, a, BUDDY, buddy_body(name="มีน"))
    prep = client.post(
        "/exam-preps",
        json={"title": "แคลคูลัส 1", "exam_date": str(date.today() + timedelta(days=20))},
        headers=a.headers,
    ).json()
    opened = client.post(f"/exam-preps/{prep['id']}/sessions", headers=a.headers)
    room = f"/sessions/{parse_sse(opened.text)[0][1]['session_id']}"

    with_buddy = get(client, a, room)
    put(client, a, BUDDY, NO_BUDDY)
    without = get(client, a, room)

    assert (with_buddy["tutor_name"], with_buddy["buddy_name"]) == ("พี่ฟ้า", "มีน")
    assert (without["tutor_name"], without["buddy_name"]) == ("พี่ฟ้า", None)


# --- tenants (AC-tenant) ------------------------------------------------------------------


@pytest.mark.parametrize("table", ["tutor_profiles", "buddy_profiles"])
def test_SA06_persona_rows_are_private(
    client: TestClient,  # noqa: F811
    admin: Client,  # noqa: F811
    make_user: Callable[[], User],  # noqa: F811
    table: str,
) -> None:
    """AC-tenant: through the API and through a client that carries only A's JWT."""
    a, b = make_user(), make_user()
    for user, name in [(a, "เอ"), (b, "บี")]:
        put(client, user, TUTOR, tutor_body(name=name))
        put(client, user, BUDDY, buddy_body(name=name))
    path = TUTOR if table == "tutor_profiles" else BUDDY
    assert get(client, a, path)["params"]["name"] == "เอ"
    assert get(client, b, path)["params"]["name"] == "บี"

    direct = create_client(
        _URL,
        _ANON_KEY,
        ClientOptions(headers={"Authorization": f"Bearer {a.token}"}, **_NO_SESSION),
    )
    before = rows_of(admin, table, b)
    visible = direct.table(table).select("user_id").execute().data
    assert {r["user_id"] for r in visible} == {a.user_id}
    hacked = direct.table(table).update({"version": 99}).eq("user_id", b.user_id).execute()
    assert hacked.data == []
    assert direct.table(table).delete().eq("user_id", b.user_id).execute().data == []
    for tenant_id, user_id in [
        (b.tenant_id, b.user_id),
        (a.tenant_id, b.user_id),
        (b.tenant_id, a.user_id),
    ]:
        with pytest.raises(APIError) as refused:
            direct.table(table).insert(
                {"tenant_id": tenant_id, "user_id": user_id, "params": {}, "version": 99}
            ).execute()
        assert refused.value.code == "42501"
    assert rows_of(admin, table, b) == before
