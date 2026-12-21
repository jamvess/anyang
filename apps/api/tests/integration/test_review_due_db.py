"""The room counts a session's review problems, on local Supabase with real RLS
(specs/features/planner/review-due.md §2.3 item 1 · AC-tenant · SA-06, TM-17).

Rows are seeded with the service role (admin) and read with each user's JWT, so RLS applies.
Helpers and users come from test_planner_db.py and test_room_sessions_db.py.

Interface this test expects (to be built by /implement-feature):
- `SupabaseProblemRepository.review_problems(session_id) -> int`
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from supabase import Client

from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _insert, _prep, _session, _topic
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
