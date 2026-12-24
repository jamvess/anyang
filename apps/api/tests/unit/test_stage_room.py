"""The stage machine in the tutor room on the database (specs/features/tutor/stage-room.md §2 ·
AC-1 to AC-21 · TM-03, TM-04, AM-08, TM-16, TM-19, SM-12).

No network. The fakes of test_planner_room.py and test_review_due_room.py, plus the stage columns
of `topic_progress` on the store's rows (one row per topic, as in the table: the BKT write and
the stage write change their own columns only). SymPy is real. The clock is fixed by `get_now`
(12:00 in Bangkok on TODAY). Every difficulty, level and limit comes from app/domain and the
config.

Interfaces these tests expect (to be built by /implement-feature):
- `SkillFacts.exam_freq: int` (`topic_skills.exam_freq` · spec §2.1 item 2)
- `save_topic_progress(..., skill_coverage={skill_id: n})` with the BKT write (§2.2 item 1)
- the room calls the `PlannerRepository` stage methods of planner-db.md §2.4-2.6 (`topic_stage`,
  `save_topic_stage`, `skill_counts`, `save_session_stage`)
"""

import uuid
from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import planner as planner_db
from app.db.exam_preps import DbUnavailableError
from app.db.planner import TopicStageFacts
from app.db.room_problems import ProgressFacts, SkillFacts, get_problem_repository
from app.domain.bkt import update_mastery
from app.main import app
from app.services.dev_uploads import get_local_mode
from app.services.room_problems import NONE
from tests.unit import test_planner_room as planner_room
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_planner_room import (
    CFG,
    DAYS,
    TIGHT_BAND,
    Latest,
    PlannerProblemRepo,
    daily_for,
    exam,
    level_of,
    only,
    open_room,
    progress,
    topic,
)
from tests.unit.test_review_due_room import (
    HIGH,
    TODAY,
    ReviewPlannerRepo,
    ReviewProblemRepo,
    passed_row,
)
from tests.unit.test_room_answers_db import (
    RIGHT_ROUND,
    WRONG_ROUND,
    classify,
    directive_of,
    factor_problem,
    typed,
)
from tests.unit.test_room_problems_api import (
    FACTOR,
    LIMIT,
    P_INIT,
    block,
    generated,
    names,
    requests,
)
from tests.unit.test_room_sessions_api import NOW
from tests.unit.test_topic_progress_db import Room

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in
room = planner_room.room  # uses this file's `store` and `planner`

PROBE_D = CFG.stages.probe_difficulty
START_D = CFG.stages.practice_start_difficulty
DROP = CFG.stages.verify_difficulty_drop
MAX_FAILS = CFG.park.max_fail_streak_per_skill
MAX_TODAY = CFG.park.max_problems_per_skill_per_day
NEED = CFG.done.min_independent_correct_per_skill
CAP3 = CFG.done.three_star_final_difficulty  # ★★★ in normal
GIVE_UP = '{"is_answer": false, "lines": [], "give_up": true}'


# --- fakes --------------------------------------------------------------------------------------


@dataclass
class StageProblemRepo(ReviewProblemRepo):
    """review-due's fake whose BKT write changes only the columns it sends (an upsert), so the
    stage columns written by the planner repository stay on the row; ``fail_skill_list`` makes
    `list_skills` fail (self-review)."""

    fail_skill_list: bool = False

    def list_skills(self, topic_id: uuid.UUID) -> list[SkillFacts]:
        if self.fail_skill_list:
            raise DbUnavailableError("select topic_skills")
        return super().list_skills(topic_id)

    def save_topic_progress(self, **fields: Any) -> None:
        if self.fail_progress:
            raise DbUnavailableError("upsert topic_progress")
        self.rows[fields["topic_id"]] = {**self.rows.get(fields["topic_id"], {}), **fields}

    # Added for Park in the planner's input (park-return.md §2.2 item 1 · `list_progress` reads
    # the stage columns); no assertion changed.
    @staticmethod
    def _facts(row: dict[str, Any]) -> ProgressFacts:
        return replace(
            PlannerProblemRepo._facts(row),
            stage=row.get("stage"),
            parked_reason=row.get("parked_reason"),
            parked_at=row.get("parked_at"),
        )


@dataclass
class StagePlannerRepo(ReviewPlannerRepo):
    """The stage columns of planner-db.md §2.4-2.6 on the store's rows: `save_topic_stage`
    updates the row, or inserts one at `bkt.p_init` (§2.5 item 2) · `parked_*` as in §2.5 item 3.
    `counts` is what `skill_counts` gives for each topic (problems of today, this one included)."""

    rows: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    counts: dict[uuid.UUID, dict[uuid.UUID, int]] = field(default_factory=dict)
    saved_stages: list[dict[str, Any]] = field(default_factory=list)
    session_stages: list[dict[str, Any]] = field(default_factory=list)
    fail_stage: bool = False
    fail_counts: bool = False
    fail_save_stage: bool = False

    def topic_stage(self, topic_id: uuid.UUID) -> TopicStageFacts | None:
        if self.fail_stage:
            raise DbUnavailableError("select topic_progress stage")
        row = self.rows.get(topic_id)
        if row is None:
            return None
        return TopicStageFacts(
            stage=row.get("stage"),
            fail_streak=row.get("fail_streak", 0),
            skill_coverage=dict(row.get("skill_coverage", {})),
            parked_reason=row.get("parked_reason"),
            parked_at=row.get("parked_at"),
        )

    def save_topic_stage(self, *, exam_prep_id, topic_id, stage, fail_streak, park_reason) -> None:
        if self.fail_save_stage:
            raise DbUnavailableError("save topic stage")
        self.saved_stages.append(
            {
                "exam_prep_id": exam_prep_id,
                "topic_id": topic_id,
                "stage": stage,
                "fail_streak": fail_streak,
                "park_reason": park_reason,
            }
        )
        row = self.rows.setdefault(topic_id, progress(topic_id, P_INIT, attempts=0, d_max=0))
        row.update(stage=stage, fail_streak=fail_streak)
        if park_reason is not None:
            row.update(parked_reason=park_reason, parked_at=NOW)
        elif stage != "park":
            row.update(parked_reason=None, parked_at=None)

    def skill_counts(self, topic_id: uuid.UUID, now) -> dict[uuid.UUID, int]:
        if self.fail_counts:
            raise DbUnavailableError("select problems today")
        return dict(self.counts.get(topic_id, {}))

    def save_session_stage(self, session_id, *, stage, mode, current_topic_id) -> bool:
        if self.fail_save_stage:
            raise DbUnavailableError("save session stage")
        self.session_stages.append(
            {"session_id": session_id, "stage": stage, "mode": mode, "topic_id": current_topic_id}
        )
        return True

    # Added for park-return.md §2.2 item 2: the room's one session, started at NOW; no
    # assertion changed.
    def session_starts(self, exam_prep_id, since) -> list:
        return [s for s in (NOW,) if s > since]


@pytest.fixture
def store(signed_in: TestClient) -> StageProblemRepo:
    app.dependency_overrides[get_local_mode] = lambda: False
    problems = StageProblemRepo(topics=[])
    app.dependency_overrides[get_problem_repository] = lambda: problems
    return problems


@pytest.fixture
def planner(signed_in: TestClient, store: StageProblemRepo) -> StagePlannerRepo:
    decisions = StagePlannerRepo(rows=store.rows)
    app.dependency_overrides[planner_db.get_room_planner_repository] = lambda: decisions
    return decisions


# --- helpers ------------------------------------------------------------------------------------


def skill(name: str, exam_freq: int) -> SkillFacts:
    return SkillFacts(uuid.uuid4(), name, exam_freq=exam_freq)


def limit_topic(stars: int = 3):
    return topic("ลิมิต", 1, stars, topic_id=LIMIT.id)


def factor_topic():
    return topic("แยกตัวประกอบ", 2, 2, topic_id=FACTOR.id)


def stage(rows: dict, topic_id: uuid.UUID, name: str | None, fail_streak: int = 0, **more) -> None:
    """The stage columns on the topic's row (a row at p_init when there is none)."""
    row = rows.setdefault(topic_id, progress(topic_id, P_INIT, attempts=0, d_max=0))
    row.update(stage=name, fail_streak=fail_streak, **more)


def in_topic(
    room: Room,
    planner: StagePlannerRepo,
    a: SkillFacts,
    b: SkillFacts | None = None,
    *,
    difficulty: int = 2,
    purpose: str = "probe",
    stars: int = 3,
    mode: str = "normal",
):
    """The session works on LIMIT (its latest decision); the open problem is of skill ``a``."""
    room.problems.topics = [limit_topic(stars), factor_topic()]
    room.problems.skills = {LIMIT.id: [s for s in (a, b) if s is not None]}
    room.problems.problems[-1] = replace(
        room.problems.problems[-1], skill_id=a.id, difficulty=difficulty, purpose=purpose
    )
    planner.by_session[room.session_id] = Latest(mode, LIMIT.id)
    exam(room.repo, DAYS)


def answer_right(room: Room) -> list[tuple[str, Any]]:
    room.script(**RIGHT_ROUND, generate_problem=[generated()])
    return room.say("x^2-49 = (x-7)(x+7)")


def answer_wrong(room: Room) -> list[tuple[str, Any]]:
    room.script(**WRONG_ROUND, generate_problem=[generated()])
    return room.say("x^2-49 = (x-7)(x-7)")


def new_problem(room: Room) -> dict[str, Any]:
    return room.problems.inserted[-1]


def last_stage(planner: StagePlannerRepo, topic_id: uuid.UUID = LIMIT.id) -> dict[str, Any]:
    return [s for s in planner.saved_stages if s["topic_id"] == topic_id][-1]


def skills_block(fake) -> str:
    return block(requests(fake, "generate_problem")[-1], "skills")


def ended(store: StageProblemRepo, topic_id: uuid.UUID, skill_id, difficulty: int) -> None:
    """An earlier problem of the topic that has ended (the latest one of the topic)."""
    record = replace(
        factor_problem(uuid.uuid4()),
        id=uuid.uuid4(),
        topic_id=topic_id,
        skill_id=skill_id,
        difficulty=difficulty,
        purpose="practice",
    )
    store.problems.append(record)
    store.ended.add(record.id)


# --- opening ------------------------------------------------------------------------------------


def test_TM03_SM12_a_new_topic_opens_with_a_probe_of_its_most_examined_skill(
    signed_in, fake, repo, store, planner
):
    # AC-1
    a, b = skill("ลิมิตแทนค่า", 1), skill("ลิมิตรูปแบบ 0/0", 2)
    store.topics = [limit_topic()]
    store.skills = {LIMIT.id: [a, b]}
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert skills_block(fake) == f"s1: {b.name}"
    made = store.inserted[0]
    assert (made["skill_id"], made["purpose"]) == (b.id, "probe")
    assert made["difficulty"] == min(PROBE_D, CAP3)
    assert last_stage(planner) == {
        "exam_prep_id": room_api.PREP_ID,
        "topic_id": LIMIT.id,
        "stage": "probe",
        "fail_streak": 0,
        "park_reason": None,
    }
    session_id = uuid.UUID(events[0][1]["session_id"])
    assert planner.session_stages[-1] == {
        "session_id": session_id,
        "stage": "probe",
        "mode": "normal",
        "topic_id": LIMIT.id,
    }


@pytest.mark.parametrize(
    ("was", "purpose"), [("verify", "verify"), ("practice", "practice")], ids=["verify", "practice"]
)
def test_TM04_a_topic_in_progress_opens_at_its_stage(
    signed_in, fake, repo, store, planner, was, purpose
):
    # AC-2: the latest problem of the topic (ended) was of skill a at difficulty 3
    a, b = skill("A", 2), skill("B", 1)
    store.topics = [limit_topic()]
    store.skills = {LIMIT.id: [a, b]}
    stage(store.rows, LIMIT.id, was, fail_streak=1 if was == "verify" else 0)
    ended(store, LIMIT.id, a.id, 3)
    exam(repo, DAYS)

    open_room(signed_in, fake)

    made = store.inserted[0]
    assert (made["purpose"], made["difficulty"]) == (purpose, min(3, CAP3))
    assert made["skill_id"] == a.id  # verify: the same skill · practice: a is still open


def test_TM04_an_open_problem_is_shown_without_the_stage_machine(
    signed_in, fake, repo, store, planner
):
    # AC-3
    store.topics = [limit_topic()]
    store.skills = {LIMIT.id: [skill("A", 1)]}
    store.problems.append(replace(factor_problem(uuid.uuid4()), topic_id=LIMIT.id))
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert "problem" in names(events)
    assert requests(fake, "generate_problem") == []
    assert planner.saved_stages == []


def test_SM12_a_topic_without_skills_gets_a_probe_with_no_skill(
    signed_in, fake, repo, store, planner
):
    # AC-4
    store.topics = [limit_topic()]
    store.skills = {}
    exam(repo, DAYS)

    open_room(signed_in, fake)

    assert skills_block(fake) == NONE
    made = store.inserted[0]
    assert (made["skill_id"], made["purpose"]) == (None, "probe")


@pytest.mark.parametrize(
    ("today", "parked"), [(MAX_TODAY - 1, False), (MAX_TODAY, True)], ids=["max-1", "max"]
)
def test_TM19_the_opening_parks_a_skill_that_had_its_problems_today(
    signed_in, fake, repo, store, planner, today, parked
):
    # AC-5: the probe's skill already had `today` problems today
    b = skill("B", 2)
    store.topics = [limit_topic(), factor_topic()]
    store.skills = {LIMIT.id: [b]}
    planner.counts[LIMIT.id] = {b.id: today}
    exam(repo, DAYS)

    open_room(signed_in, fake)

    made = store.inserted[0]
    if parked:
        assert last_stage(planner)["stage"] == "park"
        assert last_stage(planner)["park_reason"] == "too_many_today"
        assert made["topic_id"] == FACTOR.id
    else:
        assert (made["topic_id"], made["purpose"]) == (LIMIT.id, "probe")


def test_TM19_no_problem_when_the_only_topic_is_parked(signed_in, fake, repo, store, planner):
    # AC-5: no other topic → the room opens without a problem (no_topic)
    b = skill("B", 2)
    store.topics = [limit_topic()]
    store.skills = {LIMIT.id: [b]}
    planner.counts[LIMIT.id] = {b.id: MAX_TODAY}
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert "problem" not in names(events)
    assert store.inserted == []


# --- after an answer ----------------------------------------------------------------------------


def test_TM03_TM16_a_right_probe_counts_the_skill_and_practises_the_next_one(room: Room, planner):
    # AC-6
    a, b = skill("A", 2), skill("B", 1)
    in_topic(room, planner, a, b)

    answer_right(room)

    assert room.problems.rows[LIMIT.id]["skill_coverage"] == {a.id: 1}
    made = new_problem(room)
    assert (made["skill_id"], made["purpose"]) == (b.id, "practice")
    assert made["difficulty"] == min(START_D, CAP3)
    assert (last_stage(planner)["stage"], last_stage(planner)["fail_streak"]) == ("practice", 0)


def test_AM08_a_wrong_answer_is_explained_then_verified_on_the_same_skill(room: Room, planner):
    # AC-7
    a, b = skill("A", 2), skill("B", 1)
    in_topic(room, planner, a, b, difficulty=3)

    answer_wrong(room)

    assert directive_of(requests(room.fake, "explain_check")[-1]) == "reveal"
    made = new_problem(room)
    assert (made["skill_id"], made["purpose"]) == (a.id, "verify")
    assert made["difficulty"] == min(max(3 - DROP, 1), CAP3)
    assert (last_stage(planner)["stage"], last_stage(planner)["fail_streak"]) == ("verify", 1)
    assert room.problems.rows[LIMIT.id].get("skill_coverage", {}) == {}


def test_TM04_a_right_verify_goes_back_to_practice(room: Room, planner):
    # AC-8
    a, b = skill("A", 2), skill("B", 1)
    in_topic(room, planner, a, b, purpose="verify")
    stage(room.problems.rows, LIMIT.id, "verify", fail_streak=1)

    answer_right(room)

    assert (last_stage(planner)["stage"], last_stage(planner)["fail_streak"]) == ("practice", 0)
    assert new_problem(room)["purpose"] == "practice"


@pytest.mark.parametrize(
    ("before", "parked"), [(MAX_FAILS - 2, False), (MAX_FAILS - 1, True)], ids=["max-2", "max-1"]
)
def test_TM19_the_fail_streak_parks_the_topic_at_its_limit(room: Room, planner, before, parked):
    # AC-9
    assert MAX_FAILS >= 2
    a = skill("A", 2)
    in_topic(room, planner, a, purpose="verify")
    stage(room.problems.rows, LIMIT.id, "verify", fail_streak=before)

    answer_wrong(room)

    saved = last_stage(planner)
    made = new_problem(room)
    if parked:
        assert (saved["stage"], saved["fail_streak"], saved["park_reason"]) == (
            "park",
            MAX_FAILS,
            "fail_streak",
        )
        assert (made["topic_id"], made["purpose"]) == (FACTOR.id, "probe")
    else:
        assert (saved["stage"], saved["fail_streak"]) == ("verify", MAX_FAILS - 1)
        assert (made["topic_id"], made["purpose"]) == (LIMIT.id, "verify")


@pytest.mark.parametrize("right", [True, False], ids=["after right", "after wrong"])
@pytest.mark.parametrize(
    ("today", "parked"), [(MAX_TODAY - 1, False), (MAX_TODAY, True)], ids=["max-1", "max"]
)
def test_TM19_the_problems_of_today_park_the_next_skill(room: Room, planner, right, today, parked):
    # AC-10: right → the next skill is b · wrong → the verify is of a
    a, b = skill("A", 2), skill("B", 1)
    in_topic(room, planner, a, b)
    planner.counts[LIMIT.id] = {(b if right else a).id: today}

    (answer_right if right else answer_wrong)(room)

    made = new_problem(room)
    if parked:
        assert last_stage(planner)["park_reason"] == "too_many_today"
        assert made["topic_id"] == FACTOR.id
    else:
        assert made["topic_id"] == LIMIT.id
        assert made["skill_id"] == (b if right else a).id


def test_TM16_a_passed_topic_is_done_and_the_planner_moves_on(room: Room, planner):
    # AC-11: one skill on the exam; this right answer at the target covers it and passes
    mastery = CFG.bkt.mastery_threshold - 0.01
    assert update_mastery(mastery, True, CFG.bkt) >= CFG.bkt.mastery_threshold
    a = skill("A", 1)
    in_topic(room, planner, a, difficulty=CAP3, purpose="practice")
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, mastery, d_max=CAP3)

    answer_right(room)

    assert room.problems.rows[LIMIT.id]["level"] == "passed"
    assert (last_stage(planner)["stage"], last_stage(planner)["fail_streak"]) == ("done", 0)
    made = new_problem(room)
    assert (made["topic_id"], made["purpose"]) == (FACTOR.id, "probe")


@pytest.mark.parametrize(
    ("answered", "passes"),
    [("other", False), ("exam", True), ("no skills", True)],
    ids=["exam skill at need-1", "exam skill reaches need", "topic without skills"],
)
def test_TM16_a_topic_passes_only_with_its_exam_skills_covered(
    room: Room, planner, answered, passes
):
    # AC-12: mastery and d_max are enough; only the coverage decides
    exam_skill, other = skill("A", 1), skill("Z", 0)
    in_topic(room, planner, other if answered == "other" else exam_skill, difficulty=CAP3)
    if answered == "no skills":
        room.problems.skills = {}
        room.problems.problems[-1] = replace(room.problems.problems[-1], skill_id=None)
    else:
        room.problems.skills = {LIMIT.id: [exam_skill, other]}
    room.problems.rows[LIMIT.id] = progress(
        LIMIT.id, HIGH, d_max=CAP3, skill_coverage={exam_skill.id: NEED - 1}
    )

    answer_right(room)

    assert (room.problems.rows[LIMIT.id]["level"] == "passed") is passes
    if not passes:
        assert new_problem(room)["skill_id"] == exam_skill.id


@pytest.mark.parametrize(("covered", "passes"), [(NEED - 1, False), (NEED, True)])
def test_TM16_the_planner_sees_the_level_with_the_coverage(
    signed_in, fake, repo, store, planner, covered, passes
):
    # AC-12: the level the planner and the card read
    a = skill("A", 1)
    store.topics = [limit_topic(), factor_topic()]
    store.skills = {LIMIT.id: [a]}
    store.rows[LIMIT.id] = progress(LIMIT.id, HIGH, d_max=CAP3, skill_coverage={a.id: covered})
    exam(repo, DAYS)

    open_room(signed_in, fake)

    limit = next(t for t in only(planner)["inputs"].topics if t.id == LIMIT.id)
    assert (limit.level == "passed") is passes


def test_TM04_an_answer_that_does_not_end_the_problem_moves_no_stage(room: Room, planner):
    # AC-13: a right answer with no working gets ask_working
    in_topic(room, planner, skill("A", 2))
    room.script(typed_answer=[typed(["(x-7)(x+7)"])], check_answer=[classify("correct")])
    room.script(explain_check=["ขอวิธีทำด้วย"])

    room.say("(x-7)(x+7)")

    assert planner.saved_stages == []
    assert room.problems.rows.get(LIMIT.id, {}).get("skill_coverage", {}) == {}


def test_AM08_giving_up_is_taught_and_verified(room: Room, planner):
    # AC-14
    a = skill("A", 2)
    in_topic(room, planner, a)
    room.script(typed_answer=[GIVE_UP], explain_check=["ดูเฉลยนะ"], generate_problem=[generated()])

    room.say("ขอเฉลย")

    assert (last_stage(planner)["stage"], last_stage(planner)["fail_streak"]) == ("verify", 1)
    made = new_problem(room)
    assert (made["skill_id"], made["purpose"]) == (a.id, "verify")


@pytest.mark.parametrize("right", [True, False], ids=["right review", "wrong review"])
def test_TM17_TM04_a_review_answer_goes_through_the_stage_machine(room: Room, planner, right):
    # AC-15: the review problem has no skill; FACTOR is not due
    a = skill("A", 2)
    room.problems.topics = [limit_topic(), factor_topic()]
    room.problems.skills = {LIMIT.id: [a]}
    room.problems.problems[-1] = replace(room.problems.problems[-1], purpose="review")
    # passed: its exam skill is covered (§2.2 · Jam ok 2026-12-22)
    room.problems.rows[LIMIT.id] = passed_row(LIMIT.id, TODAY) | {"skill_coverage": {a.id: NEED}}
    room.problems.rows[FACTOR.id] = passed_row(FACTOR.id, None, step=0)
    planner.by_session[room.session_id] = Latest("normal", None, LIMIT.id)  # the review_due row
    exam(room.repo, DAYS)

    (answer_right if right else answer_wrong)(room)

    if right:
        assert last_stage(planner)["stage"] == "done"
    else:
        made = new_problem(room)
        assert (made["topic_id"], made["skill_id"], made["purpose"]) == (LIMIT.id, a.id, "verify")
        assert planner.recorded[-1]["decision"].reason_code == "continue_topic"


def test_TM04_a_review_in_the_middle_keeps_the_verify_for_later(room: Room, planner):
    # AC-16: FACTOR is due, so the planner puts its review before LIMIT's verify
    a = skill("A", 2)
    in_topic(room, planner, a)
    room.problems.rows[FACTOR.id] = passed_row(FACTOR.id, TODAY)

    answer_wrong(room)

    assert last_stage(planner, LIMIT.id)["stage"] == "verify"
    made = new_problem(room)
    assert (made["topic_id"], made["purpose"]) == (FACTOR.id, "review")


def test_TM18_practice_stays_at_the_cap_of_the_mode(room: Room, planner):
    # AC-17: ★★ in tight · one skill, already worked on, at the cap
    cap = CFG.done.tight_mode_two_star_difficulty
    assert cap < CFG.done.two_star_final_difficulty  # normal would go one level up
    a = skill("A", 1)
    in_topic(room, planner, a, difficulty=cap, purpose="practice", stars=2, mode="tight")
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, P_INIT, attempts=1, d_max=cap)

    answer_right(room)

    made = new_problem(room)
    assert (made["skill_id"], made["difficulty"]) == (a.id, cap)


# --- Park and the session ----------------------------------------------------------------------


def test_TM19_a_topic_parked_in_this_session_is_not_planned_again(room: Room, planner):
    # AC-18: LIMIT was parked in this session; the open problem is FACTOR's
    room.problems.topics = [limit_topic(), factor_topic()]
    room.problems.problems[-1] = replace(room.problems.problems[-1], topic_id=FACTOR.id)
    stage(
        room.problems.rows, LIMIT.id, "park", MAX_FAILS, parked_reason="fail_streak", parked_at=NOW
    )
    planner.by_session[room.session_id] = Latest("normal", FACTOR.id)
    exam(room.repo, DAYS)

    answer_right(room)

    # park-return.md §2.2 item 4 (Jam ok 2026-12-24): the planner gets LIMIT as waiting (0
    # sessions since its Park) and leaves it out itself, in place of the room's exclusion
    [limit] = [t for t in planner.recorded[-1]["inputs"].topics if t.id == LIMIT.id]
    assert limit.parked_sessions == 0
    assert planner.recorded[-1]["decision"].topic_id != LIMIT.id


def test_TM19_a_topic_parked_in_an_earlier_session_starts_again_with_a_probe(
    signed_in, fake, repo, store, planner
):
    # AC-18
    store.topics = [limit_topic()]
    store.skills = {LIMIT.id: [skill("A", 1)]}
    stage(
        store.rows,
        LIMIT.id,
        "park",
        MAX_FAILS,
        parked_reason="fail_streak",
        parked_at=NOW - timedelta(days=1),
    )
    exam(repo, DAYS)

    open_room(signed_in, fake)

    assert store.inserted[0]["purpose"] == "probe"
    assert last_stage(planner) == {
        "exam_prep_id": room_api.PREP_ID,
        "topic_id": LIMIT.id,
        "stage": "probe",
        "fail_streak": 0,
        "park_reason": None,
    }
    assert store.rows[LIMIT.id]["parked_reason"] is None


# --- passed topics the planner chooses ---------------------------------------------------------


@pytest.mark.parametrize(
    ("days", "reason"),
    [(DAYS, "all_passed"), (CFG.planner.final_mode_days_left, "final_review")],
    ids=["all passed", "final"],
)
def test_TM01_TM18_a_passed_topic_the_planner_chooses_gets_a_problem_by_the_old_rule(
    signed_in, fake, repo, store, planner, days, reason
):
    # AC-24: no skills; LIMIT was practised before (an ended problem), so the old rule says practice
    store.topics = [limit_topic(), factor_topic()]
    store.skills = {}
    store.rows[LIMIT.id] = passed_row(LIMIT.id, None, step=0)
    store.rows[FACTOR.id] = passed_row(FACTOR.id, None, step=0)
    ended(store, LIMIT.id, None, 2)
    exam(repo, days)

    open_room(signed_in, fake)

    assert only(planner)["decision"].reason_code == reason
    made = store.inserted[0]
    assert (made["topic_id"], made["purpose"], made["difficulty"]) == (LIMIT.id, "practice", CAP3)
    assert planner.saved_stages == []


def test_TM01_a_passed_topic_answered_right_is_done_and_the_room_goes_on(room: Room, planner):
    # AC-24
    room.problems.topics = [limit_topic(), factor_topic()]
    room.problems.skills = {}
    room.problems.rows[LIMIT.id] = passed_row(LIMIT.id, None, step=0)
    room.problems.rows[FACTOR.id] = passed_row(FACTOR.id, None, step=0)
    planner.by_session[room.session_id] = Latest("normal", LIMIT.id)
    exam(room.repo, DAYS)

    answer_right(room)

    assert last_stage(planner)["stage"] == "done"
    assert planner.recorded[-1]["decision"].reason_code == "all_passed"
    assert room.problems.inserted != []


# --- failures -----------------------------------------------------------------------------------


@pytest.mark.parametrize("failing", ["fail_stage", "fail_counts"])
def test_TM04_a_failed_read_gives_the_problem_by_the_old_rule(room: Room, planner, failing):
    # AC-19: no stage write; the target difficulty of the mode and every skill
    a, b = skill("A", 2), skill("B", 1)
    in_topic(room, planner, a, b)
    setattr(planner, failing, True)

    events = answer_wrong(room)

    assert planner.saved_stages == []
    made = new_problem(room)
    assert made["difficulty"] == CAP3
    assert made["purpose"] in ("practice", "probe")
    assert skills_block(room.fake) == f"s1: {a.name}\ns2: {b.name}"
    assert names(events)[-1] == "done"


def test_TM04_a_failed_stage_write_still_gives_the_steps_problem(room: Room, planner):
    # AC-20
    a = skill("A", 2)
    in_topic(room, planner, a)
    planner.fail_save_stage = True

    answer_wrong(room)

    made = new_problem(room)
    assert (made["skill_id"], made["purpose"]) == (a.id, "verify")


def test_TM03_no_next_problem_when_the_steps_problem_cannot_be_made(room: Room, planner):
    # AC-21
    a = skill("A", 2)
    in_topic(room, planner, a)
    tries = 1 + CFG.checker.max_generate_retries
    room.script(**WRONG_ROUND, generate_problem=[RuntimeError("down")] * tries)

    room.say("x^2-49 = (x-7)(x-7)")

    assert room.problems.inserted == []
    assert room.problems.session_problem(room.session_id) is None
    assert last_stage(planner)["stage"] == "verify"


# --- self-review (Jam ok 2026-12-22) -------------------------------------------------------------


def test_TM19_the_step_is_saved_even_when_the_explanation_fails(room: Room, planner):
    # AC-25: the step is saved with the BKT step, before the tutor speaks
    in_topic(room, planner, skill("A", 2))
    room.script(**{**WRONG_ROUND, "explain_check": [RuntimeError("down")] * 5})

    room.say("x^2-49 = (x-7)(x-7)")

    assert (last_stage(planner)["stage"], last_stage(planner)["fail_streak"]) == ("verify", 1)


def test_TM16_skills_that_cannot_be_read_never_pass_a_topic(room: Room, planner):
    # AC-26: the answer writes nothing (no level from a wrong start)
    in_topic(room, planner, skill("A", 1), difficulty=CAP3, purpose="practice")
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, HIGH, d_max=CAP3)
    room.problems.fail_skill_list = True

    answer_right(room)

    row = room.problems.rows[LIMIT.id]
    assert (row["level"], row["attempts_n"]) == ("developing", 5)


def test_TM16_the_planner_sees_unread_skills_as_not_covered(signed_in, fake, repo, store, planner):
    # AC-26: the card and the planner
    store.topics = [limit_topic()]
    store.rows[LIMIT.id] = progress(LIMIT.id, HIGH, d_max=CAP3)
    store.fail_skill_list = True
    exam(repo, DAYS)

    open_room(signed_in, fake)

    assert only(planner)["inputs"].topics[0].level != "passed"


def test_TM18_the_start_reads_the_level_in_the_mode_of_the_session(
    signed_in, fake, repo, store, planner
):
    # AC-27: the opening turns tight; G passed at tight's target, not at normal's
    g, f = topic("กราฟ", 1, 2), topic("ฟังก์ชัน", 2, 2)
    store.topics = [g, f]
    store.skills = {}
    assert level_of(HIGH, 5, 2, 2, "normal") != "passed"
    assert level_of(HIGH, 5, 2, 2, "tight") == "passed"
    store.rows[g.id] = progress(g.id, HIGH, d_max=2)
    exam(repo, DAYS, daily_for(TIGHT_BAND, 2))

    open_room(signed_in, fake)

    decision = only(planner)["decision"]
    assert (decision.mode, decision.topic_id) == ("tight", g.id)
    assert planner.saved_stages == []  # passed in the session's mode: the old rule (§2.3 3a)
