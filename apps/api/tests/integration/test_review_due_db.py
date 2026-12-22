"""The room counts a session's review problems, on local Supabase with real RLS
(specs/features/planner/review-due.md §2.3 item 1 · AC-tenant · SA-06, TM-17).

Rows are seeded with the service role (admin) and read with each user's JWT, so RLS applies.
Helpers and users come from test_planner_db.py and test_room_sessions_db.py.

Interface this test expects (to be built by /implement-feature):
- `SupabaseProblemRepository.review_problems(session_id) -> int`
- `SupabasePlannerRepository.latest_decision`: the topic of a `review_due` row is its
  `reason_topic_id` (AC-19 · self-review · Jam ok 2026-12-22), and `review_topic_id` is the
  topic it reviewed, None for other rows (AC-14 · self-review round 2)
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from supabase import Client

from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import (
    BKK,
    _decision_row,
    _insert,
    _prep,
    _session,
    _topic,
    repo,
)
from tests.integration.test_planner_room_db import problems_of
from tests.integration.test_room_sessions_db import User

admin = room_db.admin
make_user = room_db.make_user


def _problem(admin: Client, user: User, session: str, topic: str, purpose: str) -> str:
    row: dict[str, Any] = {
        "tenant_id": user.tenant_id,
        "session_id": session,
        "topic_id": topic,
        "source": "generated",
        "text": "1+1",
        "reference_answer": "2",
        "answer_format": "numeric",
        "difficulty": 1,
        "purpose": purpose,
    }
    return _insert(admin, "problems", row)


def test_SA06_TM17_review_problems_count_the_sessions_reviews_for_the_owner_only(
    admin: Client, make_user: Callable[[], User]
) -> None:
    a, b = make_user(), make_user()
    prep = _prep(admin, a)
    topic = _topic(admin, a.tenant_id, prep, 1)
    session, other = _session(admin, a, prep), _session(admin, a, prep)
    for purpose in ("review", "review", "practice"):
        _problem(admin, a, session, topic, purpose)
    _problem(admin, a, other, topic, "review")

    assert problems_of(a).review_problems(UUID(session)) == 2
    assert problems_of(a).review_problems(UUID(_session(admin, a, prep))) == 0
    assert problems_of(b).review_problems(UUID(session)) == 0


def test_TM17_TM01_a_review_row_keeps_the_open_topic_it_came_before(
    admin: Client, make_user: Callable[[], User]
) -> None:
    # AC-19: the mode of the newest row; the topic of a review_due row is its reason_topic_id
    user = make_user()
    prep = _prep(admin, user)
    due, open_one = _topic(admin, user.tenant_id, prep, 1), _topic(admin, user.tenant_id, prep, 2)
    session = _session(admin, user, prep)
    base = datetime(2026, 12, 1, 9, 0, tzinfo=BKK)
    rows: list[tuple[str, str, dict[str, Any]]] = [
        ("normal", "continue_topic", {"topic_id": open_one}),
        ("tight", "review_due", {"topic_id": due, "reason_topic_id": open_one}),
    ]
    for minutes, (mode, reason, decided) in enumerate(rows):
        at = (base + timedelta(minutes=minutes)).isoformat()
        admin.table("planner_decisions").insert(
            _decision_row(
                user, session, prep, mode, reason_code=reason, decision=decided, created_at=at
            )
        ).execute()

    for latest in (
        repo(user).latest_decision(UUID(prep)),
        repo(user).latest_decision(UUID(prep), UUID(session)),
    ):
        assert latest is not None
        assert (latest.mode, latest.topic_id) == ("tight", UUID(open_one))
        assert latest.review_topic_id == UUID(due)

    alone = _session(admin, user, prep)
    admin.table("planner_decisions").insert(
        _decision_row(
            user, alone, prep, "normal", reason_code="review_due", decision={"topic_id": due}
        )
    ).execute()
    first = repo(user).latest_decision(UUID(prep), UUID(alone))
    assert first is not None and first.topic_id is None
    assert first.review_topic_id == UUID(due)

    other = _session(admin, user, prep)
    admin.table("planner_decisions").insert(
        _decision_row(
            user, other, prep, "normal", reason_code="continue_topic", decision={"topic_id": due}
        )
    ).execute()
    plain = repo(user).latest_decision(UUID(prep), UUID(other))
    assert plain is not None and plain.review_topic_id is None
