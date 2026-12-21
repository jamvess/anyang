"""What the room reads for the planner, on local Supabase with real RLS
(specs/features/planner/planner-room.md §2.1 · AC-tenant · SA-06, TM-18).

Rows are seeded with the service role (admin) and read with each user's JWT, so RLS applies.
Helpers and users come from test_planner_db.py and test_room_sessions_db.py.

Interfaces these tests expect (to be built by /implement-feature):
- `SupabasePlannerRepository.latest_decision(prep_id, session_id=None)` → an object with `mode`
  and `topic_id` (UUID or None) of the newest row of the prep, or of the session when given
  (`created_at`, then `id`), or None
- `SupabaseProblemRepository.skill_totals(prep_id) -> dict[UUID, int]`
- `list_topics` reads `prereq_ids`, `list_progress` reads `skill_coverage`, `get_prep` reads
  `daily_minutes`
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.room import SupabaseRoomRepository
from app.db.room_problems import SupabaseProblemRepository
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import (
    BKK,
    P_INIT,
    _decision_row,
    _prep,
    _session,
    _skill,
    _topic,
    repo,
)
from tests.integration.test_room_problems_db import user_client
from tests.integration.test_room_sessions_db import User

admin = room_db.admin
make_user = room_db.make_user


def problems_of(user: User) -> SupabaseProblemRepository:
    return SupabaseProblemRepository(lambda: user_client(user))


def test_TM18_latest_decision_is_the_newest_row_of_the_prep_with_its_topic(
    admin: Client, make_user: Callable[[], User]
) -> None:
    user = make_user()
    prep, other_prep = _prep(admin, user), _prep(admin, user)
    t1, t2 = _topic(admin, user.tenant_id, prep, 1), _topic(admin, user.tenant_id, prep, 2)
    session = _session(admin, user, prep)
    other = _session(admin, user, other_prep)
    base = datetime(2026, 12, 1, 9, 0, tzinfo=BKK)
    rows: list[tuple[str, str, str, dict[str, Any]]] = [
        (session, prep, "normal", {"topic_id": t1}),
        (session, prep, "tight", {"topic_id": t2}),
        (other, other_prep, "final", {"topic_id": None}),
    ]
    for minutes, (session_id, prep_id, mode, decided) in enumerate(rows):
        at = (base + timedelta(minutes=minutes)).isoformat()
        admin.table("planner_decisions").insert(
            _decision_row(user, session_id, prep_id, mode, decision=decided, created_at=at)
        ).execute()

    latest = repo(user).latest_decision(UUID(prep))
    assert latest is not None
    assert (latest.mode, latest.topic_id) == ("tight", UUID(t2))
    other_latest = repo(user).latest_decision(UUID(other_prep))
    assert other_latest is not None
    assert (other_latest.mode, other_latest.topic_id) == ("final", None)
    assert repo(user).latest_decision(UUID(_prep(admin, user))) is None


def test_TM18_latest_decision_of_a_session_ignores_newer_rows_of_other_sessions(
    admin: Client, make_user: Callable[[], User]
) -> None:
    user = make_user()
    prep = _prep(admin, user)
    t1, t2 = _topic(admin, user.tenant_id, prep, 1), _topic(admin, user.tenant_id, prep, 2)
    mine, later = _session(admin, user, prep), _session(admin, user, prep)
    base = datetime(2026, 12, 1, 9, 0, tzinfo=BKK)
    rows: list[tuple[str, str, dict[str, Any]]] = [
        (mine, "tight", {"topic_id": t1}),
        (later, "normal", {"topic_id": t2}),
    ]
    for minutes, (session_id, mode, decided) in enumerate(rows):
        at = (base + timedelta(minutes=minutes)).isoformat()
        admin.table("planner_decisions").insert(
            _decision_row(user, session_id, prep, mode, decision=decided, created_at=at)
        ).execute()

    own = repo(user).latest_decision(UUID(prep), UUID(mine))
    assert own is not None
    assert (own.mode, own.topic_id) == ("tight", UUID(t1))
    assert repo(user).latest_decision(UUID(prep), UUID(_session(admin, user, prep))) is None


def test_SA06_another_tenant_sees_no_latest_decision(
    admin: Client, make_user: Callable[[], User]
) -> None:
    a, b = make_user(), make_user()
    prep = _prep(admin, a)
    t1 = _topic(admin, a.tenant_id, prep, 1)
    admin.table("planner_decisions").insert(
        _decision_row(a, _session(admin, a, prep), prep, "triage", decision={"topic_id": t1})
    ).execute()

    assert repo(b).latest_decision(UUID(prep)) is None
    latest = repo(a).latest_decision(UUID(prep))
    assert latest is not None and latest.mode == "triage"


def test_SA06_TM18_skill_totals_count_the_skills_of_each_topic_for_the_owner_only(
    admin: Client, make_user: Callable[[], User]
) -> None:
    a, b = make_user(), make_user()
    prep = _prep(admin, a)
    t1, t2 = _topic(admin, a.tenant_id, prep, 1), _topic(admin, a.tenant_id, prep, 2)
    _topic(admin, a.tenant_id, prep, 3)  # no skill: not in the result (the planner counts 0)
    for topic_id in (t1, t1, t2):
        _skill(admin, a.tenant_id, topic_id)

    assert problems_of(a).skill_totals(UUID(prep)) == {UUID(t1): 2, UUID(t2): 1}
    assert problems_of(b).skill_totals(UUID(prep)) == {}


def test_TM18_the_planner_columns_are_read_back(
    admin: Client, make_user: Callable[[], User]
) -> None:
    user = make_user()
    prep = _prep(admin, user)
    admin.table("exam_preps").update({"daily_minutes": 30}).eq("id", prep).execute()
    t1, t2 = _topic(admin, user.tenant_id, prep, 1), _topic(admin, user.tenant_id, prep, 2)
    admin.table("topics").update({"prereq_ids": [t1]}).eq("id", t2).execute()
    skill = _skill(admin, user.tenant_id, t1)
    admin.table("topic_progress").insert(
        {
            "tenant_id": user.tenant_id,
            "user_id": user.user_id,
            "exam_prep_id": prep,
            "topic_id": t1,
            "mastery": P_INIT,
            "skill_coverage": {skill: 2},
        }
    ).execute()
    problems = problems_of(user)

    topics = {t.id: t for t in problems.list_topics(UUID(prep))}
    assert topics[UUID(t2)].prereq_ids == (UUID(t1),)
    assert topics[UUID(t1)].prereq_ids == ()
    [row] = problems.list_progress(UUID(prep))
    assert row.skill_coverage == {UUID(skill): 2}
    record = SupabaseRoomRepository(lambda: user_client(user)).get_prep(UUID(prep))
    assert record is not None and record.daily_minutes == 30
