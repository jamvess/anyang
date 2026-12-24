"""What Park in the room reads, on local Supabase with real RLS
(specs/features/tutor/park-return.md · AC-22, AC-23, AC-tenant · TM-19, SA-06).

Rows are seeded with the service role (admin) and read with each user's JWT, so RLS decides.

Interfaces these tests expect (to be built by /implement-feature):
- `SupabaseProblemRepository.list_progress(prep)` gives `ProgressFacts.stage`, `parked_reason`,
  `parked_at`
- `SupabasePlannerRepository.session_starts(exam_prep_id, since) -> list[datetime]`: the
  `started_at` of the user's sessions of the prep started after ``since``
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from supabase import Client

from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _insert, _prep, _same_tenant_user, repo
from tests.integration.test_room_problems_db import seed_prep_with_topic
from tests.integration.test_room_sessions_db import User
from tests.integration.test_stage_room_db import _progress, problems_of

admin = room_db.admin
make_user = room_db.make_user


def _session_at(admin: Client, user: User, prep: str, started_at: datetime) -> str:
    row = {
        "tenant_id": user.tenant_id,
        "user_id": user.user_id,
        "exam_prep_id": prep,
        "started_at": started_at.isoformat(),
    }
    return _insert(admin, "tutor_sessions", row)


def _parked_row(user: User, prep: str, topic: str, at: datetime) -> dict[str, Any]:
    return _progress(
        user,
        prep,
        topic,
        stage="park",
        fail_streak=3,
        parked_reason="prerequisite",
        parked_at=at.isoformat(),
        last_seen_at=at.isoformat(),
    )


def test_TM19_list_progress_gives_the_stage_columns(
    admin: Client, make_user: Callable[[], User]
) -> None:
    # AC-22
    owner = make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    at = datetime(2026, 12, 23, 9, 30, tzinfo=UTC)
    admin.table("topic_progress").insert(_parked_row(owner, prep, topic, at)).execute()

    [row] = problems_of(owner).list_progress(UUID(prep))

    assert (row.stage, row.parked_reason) == ("park", "prerequisite")
    assert row.parked_at == at


def test_TM19_session_starts_gives_the_preps_sessions_started_after_the_time(
    admin: Client, make_user: Callable[[], User]
) -> None:
    # AC-23: strictly after `since`; another prep of the same user is not counted
    owner = make_user()
    prep, other_prep = _prep(admin, owner), _prep(admin, owner)
    since = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
    _session_at(admin, owner, prep, since - timedelta(minutes=1))
    _session_at(admin, owner, prep, since)
    after = since + timedelta(hours=2)
    _session_at(admin, owner, prep, after)
    _session_at(admin, owner, other_prep, after)

    starts = repo(owner).session_starts(UUID(prep), since)

    assert starts == [after]


def test_SA06_session_starts_sees_only_the_users_own_sessions(
    admin: Client, make_user: Callable[[], User]
) -> None:
    # AC-tenant: a user of another tenant and another user of the same tenant
    owner, stranger = make_user(), make_user()
    neighbour = _same_tenant_user(admin, make_user, owner.tenant_id)
    prep = _prep(admin, owner)
    since = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
    _session_at(admin, owner, prep, since + timedelta(hours=1))

    assert len(repo(owner).session_starts(UUID(prep), since)) == 1
    assert repo(stranger).session_starts(UUID(prep), since) == []
    assert repo(neighbour).session_starts(UUID(prep), since) == []
