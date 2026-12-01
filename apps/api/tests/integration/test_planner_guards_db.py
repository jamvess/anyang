"""Guards of migration 0011 on real Supabase, from the self-review of #183
(specs/features/planner/planner-db.md §2.2 item 5, §2.4 item 4 · SA-06, TM-18).

A user writing through PostgREST with their own JWT: a session cannot be inserted, or moved to
another prep, with a topic outside its prep; a decision cannot carry a mode outside `Mode`.
"""

from collections.abc import Callable
from typing import Any

import pytest
from postgrest.exceptions import APIError
from supabase import Client

from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _decision_row, _prep, _session, _topic
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User

admin = room_db.admin
make_user = room_db.make_user


@pytest.fixture(scope="module")
def setup(admin: Client, make_user: Callable[[], User]) -> dict[str, Any]:
    a, b = make_user(), make_user()
    prep, prep2, prep_b = _prep(admin, a), _prep(admin, a), _prep(admin, b)
    return {
        "a": a,
        "prep": prep,
        "prep2": prep2,
        "t1": _topic(admin, a.tenant_id, prep),
        "t_other_prep": _topic(admin, a.tenant_id, prep2),
        "t_b": _topic(admin, b.tenant_id, prep_b),
    }


def _session_row(user: User, prep: str, topic: str) -> dict[str, Any]:
    return {
        "tenant_id": user.tenant_id,
        "user_id": user.user_id,
        "exam_prep_id": prep,
        "current_topic_id": topic,
    }


@pytest.mark.parametrize("topic", ["t_b", "t_other_prep"])
def test_SA06_a_session_cannot_be_inserted_with_a_topic_outside_its_prep(
    admin: Client, setup: dict[str, Any], topic: str
) -> None:
    a: User = setup["a"]

    with pytest.raises(APIError) as refused:
        user_client(a).table("tutor_sessions").insert(
            _session_row(a, setup["prep"], setup[topic])
        ).execute()

    assert refused.value.code == "42501", refused.value
    rows = admin.table("tutor_sessions").select("id").eq("current_topic_id", setup[topic])
    assert rows.execute().data == []


def test_SA06_a_session_can_be_inserted_with_a_topic_of_its_prep(setup: dict[str, Any]) -> None:
    a: User = setup["a"]

    rows = (
        user_client(a)
        .table("tutor_sessions")
        .insert(_session_row(a, setup["prep"], setup["t1"]))
        .execute()
        .data
    )

    assert rows[0]["current_topic_id"] == setup["t1"]


def test_SA06_moving_a_session_to_another_prep_keeps_no_topic_of_the_old_one(
    admin: Client, setup: dict[str, Any]
) -> None:
    a: User = setup["a"]
    session = _session(admin, a, setup["prep"])
    admin.table("tutor_sessions").update({"current_topic_id": setup["t1"]}).eq(
        "id", session
    ).execute()

    with pytest.raises(APIError) as refused:
        user_client(a).table("tutor_sessions").update({"exam_prep_id": setup["prep2"]}).eq(
            "id", session
        ).execute()

    assert refused.value.code == "42501", refused.value
    [row] = admin.table("tutor_sessions").select("exam_prep_id").eq("id", session).execute().data
    assert row["exam_prep_id"] == setup["prep"]


def test_TM18_a_decision_mode_outside_mode_is_refused(admin: Client, setup: dict[str, Any]) -> None:
    a: User = setup["a"]
    session = _session(admin, a, setup["prep"])

    with pytest.raises(APIError) as refused:
        user_client(a).table("planner_decisions").insert(
            _decision_row(a, session, setup["prep"], "hacked")
        ).execute()

    assert refused.value.code == "23514", refused.value  # check_violation
