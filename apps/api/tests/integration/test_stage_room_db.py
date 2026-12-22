"""What the stage machine in the room reads and writes, on local Supabase with real RLS
(specs/features/tutor/stage-room.md · AC-22, AC-23, AC-tenant · SM-12, TM-16, SA-06).

Rows are seeded with the service role (admin) and read or written with each user's JWT, so RLS
decides. The stage columns and `skill_counts` already have their tenant tests in
test_planner_db.py (planner-db.md); only the two new pieces are here.

Interfaces these tests expect (to be built by /implement-feature):
- `SupabaseProblemRepository.list_skills(topic_id)` gives `SkillFacts.exam_freq`
- `SupabaseProblemRepository.save_topic_progress(..., skill_coverage={skill_id: n})`
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.room_problems import SupabaseProblemRepository
from tests.integration import test_room_sessions_db as room_db
from tests.integration.test_planner_db import _insert
from tests.integration.test_room_problems_db import seed_prep_with_topic, user_client
from tests.integration.test_room_sessions_db import User

admin = room_db.admin
make_user = room_db.make_user


def problems_of(user: User) -> SupabaseProblemRepository:
    return SupabaseProblemRepository(lambda: user_client(user))


def _skill(admin: Client, user: User, topic: str, name: str, freq: int, excluded: bool) -> str:
    row = {
        "tenant_id": user.tenant_id,
        "topic_id": topic,
        "name": name,
        "exam_freq": freq,
        "excluded": excluded,
    }
    return _insert(admin, "topic_skills", row)


def _progress(user: User, prep: str, topic: str, **more: Any) -> dict[str, Any]:
    return {
        "tenant_id": user.tenant_id,
        "user_id": user.user_id,
        "exam_prep_id": prep,
        "topic_id": topic,
        "mastery": 0.5,
        "level": "developing",
        "attempts_n": 1,
        "correct_n": 1,
        "d_max": 2,
        "last_seen_at": datetime.now(UTC),
        "self_rating": None,
        "self_rated_at": None,
        **more,
    }


def test_SM12_SA06_skills_come_with_their_exam_frequency_for_the_owner_only(
    admin: Client, make_user: Callable[[], User]
) -> None:
    # AC-22 · AC-tenant: seed_prep_with_topic adds one skill with the default exam_freq
    owner, other = make_user(), make_user()
    _prep, topic = seed_prep_with_topic(admin, owner)
    on_exam = _skill(admin, owner, topic, "ก แยกกำลังสอง", 3, excluded=False)
    _skill(admin, owner, topic, "ข ตัดออก", 1, excluded=True)

    skills = problems_of(owner).list_skills(UUID(topic))

    by_id = {s.id: s for s in skills}
    assert by_id[UUID(on_exam)].exam_freq == 3
    assert all(s.name != "ข ตัดออก" for s in skills)
    assert problems_of(other).list_skills(UUID(topic)) == []


def test_TM16_SA06_skill_coverage_is_written_with_the_progress_for_its_user_only(
    admin: Client, make_user: Callable[[], User]
) -> None:
    # AC-23 · AC-tenant
    owner, other = make_user(), make_user()
    prep, topic = seed_prep_with_topic(admin, owner)
    their_prep, their_topic = seed_prep_with_topic(admin, other)
    skill = UUID(_skill(admin, owner, topic, "ก", 1, excluded=False))
    problems_of(other).save_topic_progress(**_progress(other, their_prep, their_topic))
    mine = problems_of(owner)

    mine.save_topic_progress(**_progress(owner, prep, topic, skill_coverage={skill: 1}))
    first = mine.get_topic_progress(UUID(topic))
    mine.save_topic_progress(**_progress(owner, prep, topic, mastery=0.6))  # no coverage sent
    second = mine.get_topic_progress(UUID(topic))

    assert first is not None and first.skill_coverage == {skill: 1}
    assert second is not None and second.skill_coverage == {skill: 1}
    theirs = problems_of(other).get_topic_progress(UUID(their_topic))
    assert theirs is not None and theirs.skill_coverage == {}
    assert problems_of(other).get_topic_progress(UUID(topic)) is None
