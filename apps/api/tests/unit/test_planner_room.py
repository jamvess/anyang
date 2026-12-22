"""The room chooses its topic with the planner (specs/features/planner/planner-room.md §2 ·
AC-1 to AC-9, AC-11 to AC-27).

No network. The fakes of the room (#123, #131, #132, topic-progress-db) plus a fake
`PlannerRepository` installed with `get_room_planner_repository`; SymPy is real. The clock is
fixed by `get_now` (12:00 in Bangkok on TODAY, test_room_sessions_api.py). Every expected mode,
level and difficulty comes from app/domain/planner.py, app/domain/bkt.py and the config.

Interfaces these tests expect (to be built by /implement-feature):
- `TopicFacts` gains `prereq_ids: tuple[UUID, ...] = ()` (`topics.prereq_ids`)
- `ProgressFacts` gains `skill_coverage: dict[UUID, int]` (default empty · `topic_progress`)
- `PrepRecord` gains `daily_minutes: int | None = None` (`exam_preps.daily_minutes`)
- `ProblemRepository.skill_totals(prep_id) -> dict[UUID, int]`: `topic_skills` rows per topic
- `PlannerRepository.latest_decision(prep_id, session_id=None)`: the newest row of the prep, or of
  that session when given (AC-20, AC-21 · self-review), as an object with `mode` and
  `topic_id` (None without a row)
- `app.db.planner.get_room_planner_repository`: the room's dependency, None unless the room
  repository is the Supabase one (like `get_problem_repository`)
"""

import asyncio
import math
import uuid
from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import planner as planner_db
from app.db.exam_preps import DbUnavailableError
from app.db.room_problems import ProgressFacts, get_problem_repository
from app.domain.bkt import TopicProgress, level, target_difficulty, update_mastery
from app.domain.planner import problems_per_skill
from app.domain.room import TopicFacts
from app.main import app
from app.services import room_problems as room_service
from app.services.dev_uploads import get_local_mode
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_room_answers_db import RIGHT_ROUND, factor_problem
from tests.unit.test_room_problems_api import (
    FACTOR,
    LIMIT,
    OPEN,
    SETTINGS,
    block,
    event,
    generated,
    names,
    requests,
    script,
)
from tests.unit.test_room_sessions_api import NOW, PREP_ID, TODAY, FakeRoomRepo, prep_record
from tests.unit.test_topic_progress_db import ProgressProblemRepo, Room
from tests.unit.test_tutor_reply_stream_api import parse_sse

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in

CFG = SETTINGS.learning
PPS = problems_per_skill(CFG)
MPP = CFG.planner.default_minutes_per_problem
TIGHT = CFG.planner.tight_ratio
TIGHT_BAND = (CFG.planner.tight_ratio + CFG.planner.triage_ratio) / 2  # a ratio that is tight
DAYS = CFG.planner.triage_days_left + 17  # far from triage and final by days


# --- fakes --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Latest:
    """The newest `planner_decisions` row of the prep, as `latest_decision` gives it."""

    mode: str
    topic_id: uuid.UUID | None
    review_topic_id: uuid.UUID | None = None  # the topic a review_due row reviewed (#203)


@dataclass
class FakePlannerRepo:
    """The user's `planner_decisions` rows: what was recorded, the newest of the prep and the
    newest of each session (self-review: a session reads its own rows · Jam ok 2026-12-21)."""

    recorded: list[dict[str, Any]] = field(default_factory=list)
    latest: Latest | None = None
    by_session: dict[uuid.UUID, Latest] = field(default_factory=dict)
    fail_latest: bool = False
    fail_record: bool = False
    stage_writes: list[dict[str, Any]] = field(default_factory=list)

    def record_decision(self, session_id, exam_prep_id, decision, inputs) -> None:
        if self.fail_record:
            raise DbUnavailableError("insert planner_decisions")
        self.recorded.append(
            {
                "session_id": session_id,
                "exam_prep_id": exam_prep_id,
                "decision": decision,
                "inputs": inputs,
            }
        )
        self.latest = Latest(decision.mode, decision.topic_id)  # the table's newest row
        self.by_session[session_id] = self.latest

    def latest_decision(self, exam_prep_id, session_id=None) -> Latest | None:
        if self.fail_latest:
            raise DbUnavailableError("select planner_decisions")
        return self.latest if session_id is None else self.by_session.get(session_id)

    def previous_mode(self, exam_prep_id) -> str | None:
        latest = self.latest_decision(exam_prep_id)
        return latest.mode if latest else None

    # Added for the stage machine in the room (stage-room.md §2.6 · planner-db.md §2.4-2.6):
    # no stage rows, nothing counted today, writes are kept; no assertion changed.
    def topic_stage(self, topic_id):
        return None

    def save_topic_stage(self, **fields: Any) -> None:
        self.stage_writes.append(dict(fields))

    def skill_counts(self, topic_id, now) -> dict[uuid.UUID, int]:
        return {}

    def save_session_stage(self, session_id, **fields: Any) -> bool:
        return True


@dataclass
class PlannerProblemRepo(ProgressProblemRepo):
    """topic-progress-db's fake plus the skill count of each topic and the planner's columns."""

    skill_counts: dict[uuid.UUID, int] = field(default_factory=dict)
    fail_skills: bool = False

    def skill_totals(self, prep_id) -> dict[uuid.UUID, int]:
        if self.fail_skills:
            raise DbUnavailableError("select topic_skills")
        return dict(self.skill_counts)

    @staticmethod
    def _facts(row: dict[str, Any]) -> ProgressFacts:
        return ProgressFacts(
            topic_id=row["topic_id"],
            mastery=row["mastery"],
            attempts_n=row["attempts_n"],
            level=row["level"],
            d_max=row["d_max"],
            correct_n=row["correct_n"],
            self_rating=row.get("self_rating"),
            self_rated_at=row.get("self_rated_at"),
            self_checked_at=row.get("self_checked_at"),
            last_seen_at=row.get("last_seen_at"),
            review_step=row.get("review_step", 0),
            next_review_at=row.get("next_review_at"),
            skill_coverage=row.get("skill_coverage", {}),
        )


@pytest.fixture
def store(signed_in: TestClient) -> PlannerProblemRepo:
    app.dependency_overrides[get_local_mode] = lambda: False
    problems = PlannerProblemRepo(topics=[])
    app.dependency_overrides[get_problem_repository] = lambda: problems
    return problems


@pytest.fixture
def planner(signed_in: TestClient) -> FakePlannerRepo:
    decisions = FakePlannerRepo()
    app.dependency_overrides[planner_db.get_room_planner_repository] = lambda: decisions
    return decisions


# --- helpers ------------------------------------------------------------------------------------


def topic(
    name: str,
    order: int,
    importance: int | None,
    prereqs: tuple[uuid.UUID, ...] = (),
    topic_id: uuid.UUID | None = None,
) -> TopicFacts:
    return TopicFacts(
        topic_id or uuid.uuid4(),
        name,
        order,
        importance,
        "confirmed",
        "doc",
        signal_r=1.0,
        prereq_ids=prereqs,
    )


def progress(topic_id: uuid.UUID, mastery: float, attempts: int = 5, d_max: int = 3, **more):
    return {
        "topic_id": topic_id,
        "mastery": mastery,
        "attempts_n": attempts,
        "level": "developing",
        "d_max": d_max,
        "correct_n": attempts,
        **more,
    }


def level_of(mastery: float, attempts: int, d_max: int, stars: int, mode: str) -> str:
    """The level the room computes for a topic in this mode (planner.md §11 item 1)."""
    target = target_difficulty(stars, mode, CFG)
    return level(TopicProgress(mastery, attempts, d_max), target, True, CFG)


def exam(repo: FakeRoomRepo, days: int, daily_minutes: float | None = None) -> None:
    repo.preps[PREP_ID] = prep_record(
        exam_date=TODAY + timedelta(days=days), daily_minutes=daily_minutes
    )


def daily_for(ratio: float, open_skills: int, days: int = DAYS) -> float:
    """daily_minutes that gives this need/available with the default minutes per problem."""
    return open_skills * PPS * MPP / (ratio * days)


def daily_at_exactly(ratio: float, open_skills: int, days: int = DAYS) -> float:
    """daily_minutes whose ratio is this value in floating point (AC-6 boundary)."""
    need = open_skills * PPS * MPP
    guess = need / (ratio * days)
    for daily in (guess, math.nextafter(guess, math.inf), math.nextafter(guess, 0)):
        if need / (days * daily) == ratio:
            return daily
    raise AssertionError("no daily_minutes gives this ratio exactly")


def open_room(client: TestClient, fake) -> list[tuple[str, Any]]:
    script(fake, generate_problem=[generated()], open_session=["สวัสดี"])
    return parse_sse(client.post(OPEN).text)


def focus(fake) -> str:
    return block(requests(fake, "open_session")[0], "focus")


def only(planner: FakePlannerRepo) -> dict[str, Any]:
    [row] = planner.recorded
    return row


def chosen(store: PlannerProblemRepo) -> uuid.UUID:
    return store.inserted[0]["topic_id"]


# --- opening ------------------------------------------------------------------------------------


def test_TM01_TM18_the_room_opens_on_the_planners_topic_and_records_the_decision(
    signed_in, fake, repo, store, planner
):
    # AC-1
    limit, deriv = topic("ลิมิต", 1, 3), topic("อนุพันธ์", 2, 2)
    store.topics = [limit, deriv]
    exam(repo, 20)

    events = open_room(signed_in, fake)

    assert chosen(store) == limit.id
    row = only(planner)
    decision = row["decision"]
    assert (decision.mode, decision.reason_code, decision.topic_id) == (
        "normal",
        "next_in_order",
        limit.id,
    )
    assert row["session_id"] == uuid.UUID(events[0][1]["session_id"])
    assert row["exam_prep_id"] == PREP_ID
    inputs = row["inputs"]
    assert [t.id for t in inputs.topics] == [limit.id, deriv.id]
    assert inputs.facts.days_left == 20
    assert inputs.previous_mode is None


def test_TM01_the_order_comes_before_the_importance(signed_in, fake, repo, store, planner):
    # AC-2: the demo rule took the ★★★ first (planner.md §10 item 4)
    first, second = topic("กราฟ", 1, 1), topic("ลิมิต", 2, 3)
    store.topics = [first, second]
    exam(repo, 20)

    open_room(signed_in, fake)

    assert only(planner)["decision"].mode == "normal"
    assert chosen(store) == first.id


def test_SM02_a_prerequisite_comes_first_and_the_greeting_says_why(
    signed_in, fake, repo, store, planner
):
    # AC-3
    limit_id = uuid.uuid4()
    deriv = topic("อนุพันธ์", 1, 3, prereqs=(limit_id,))
    limit = topic("ลิมิต", 2, 2, topic_id=limit_id)
    store.topics = [deriv, limit]
    exam(repo, 20)

    open_room(signed_in, fake)

    decision = only(planner)["decision"]
    assert (decision.topic_id, decision.reason_code, decision.reason_topic_id) == (
        limit.id,
        "prerequisite_first",
        deriv.id,
    )
    assert chosen(store) == limit.id
    assert focus(fake).endswith(" · ต้องใช้ก่อนเรียน อนุพันธ์")


@pytest.mark.parametrize("passed", [False, True])
def test_TM01_the_topic_of_the_last_decision_is_finished_first(
    signed_in, fake, repo, store, planner, passed
):
    # AC-4
    first, last_one = topic("กราฟ", 1, 3), topic("ลิมิต", 2, 3)
    store.topics = [first, last_one]
    mastery, d_max = (0.9995, 3) if passed else (0.6, 2)
    assert (level_of(mastery, 5, d_max, 3, "normal") == "passed") is passed
    store.rows[last_one.id] = progress(last_one.id, mastery, d_max=d_max)
    planner.latest = Latest("normal", last_one.id)
    exam(repo, 20)

    open_room(signed_in, fake)

    decision = planner.recorded[-1]["decision"]
    if passed:
        assert (decision.topic_id, decision.reason_code) == (first.id, "next_in_order")
    else:
        assert (decision.topic_id, decision.reason_code) == (last_one.id, "continue_topic")
    assert planner.recorded[-1]["inputs"].facts.current_topic_id == last_one.id


@pytest.mark.parametrize("daily", [30, None])
def test_TM18_daily_minutes_come_from_the_prep(signed_in, fake, repo, store, planner, daily):
    # AC-5
    store.topics = [topic("ลิมิต", 1, 3)]
    exam(repo, 10, daily)

    open_room(signed_in, fake)

    row = only(planner)
    minutes = CFG.planner.default_daily_minutes if daily is None else daily
    assert row["decision"].available_minutes == 10 * minutes
    assert row["inputs"].facts.daily_minutes == daily


@pytest.mark.parametrize(
    ("ratio", "mode"),
    [
        pytest.param(TIGHT * (1 - 1e-9), "normal", id="tight_ratio - e"),
        pytest.param(TIGHT, "normal", id="tight_ratio"),
        pytest.param(TIGHT * (1 + 1e-9), "tight", id="tight_ratio + e"),
    ],
)
def test_TM18_tight_starts_just_above_the_tight_ratio(
    signed_in, fake, repo, store, planner, ratio, mode
):
    # AC-6: one topic not started, no skill rows → one open skill
    store.topics = [topic("ลิมิต", 1, 3)]
    daily = daily_at_exactly(ratio, 1) if ratio == TIGHT else daily_for(ratio, 1)
    exam(repo, DAYS, daily)

    open_room(signed_in, fake)

    assert only(planner)["decision"].mode == mode


def test_TM18_the_mode_of_the_decision_is_used_by_the_whole_room(
    signed_in, fake, repo, store, planner
):
    # AC-7: no earlier decision → inputs at normal; the decision is tight → card and problem tight
    factor = topic("แยกตัวประกอบ", 1, 2)
    limit = topic("ลิมิต", 2, 3)
    graph = topic("กราฟ", 3, 2)
    store.topics = [factor, limit, graph]
    assert level_of(0.99, 5, 2, 2, "normal") != "passed"
    assert level_of(0.99, 5, 2, 2, "tight") == "passed"
    store.rows[graph.id] = progress(graph.id, 0.99, d_max=2)
    assert target_difficulty(2, "tight", CFG) != target_difficulty(2, "normal", CFG)
    exam(repo, DAYS, daily_for(TIGHT_BAND, 3))

    events = open_room(signed_in, fake)

    assert only(planner)["decision"].mode == "tight"
    assert chosen(store) == factor.id
    assert store.inserted[0]["difficulty"] == target_difficulty(2, "tight", CFG)
    card = event(events, "progress_card")
    [graph_card] = [t for t in card["topics"] if t["id"] == str(graph.id)]
    assert graph_card["level"] == "passed"


def test_TM18_the_levels_given_to_the_planner_use_the_previous_mode(
    signed_in, fake, repo, store, planner
):
    # AC-8 (planner.md §11 item 1)
    factor, graph = topic("แยกตัวประกอบ", 1, 2), topic("กราฟ", 2, 2)
    store.topics = [factor, graph]
    assert level_of(0.99, 5, 2, 2, "normal") != "passed"
    store.rows[graph.id] = progress(graph.id, 0.99, d_max=2)
    planner.latest = Latest("tight", None)
    exam(repo, 20)

    open_room(signed_in, fake)

    levels = {t.id: t.level for t in only(planner)["inputs"].topics}
    assert levels[graph.id] == "passed"
    assert only(planner)["inputs"].previous_mode == "tight"


BASE_FOCUS = "ลิมิต · ความสำคัญ 3/3 · ยังไม่เริ่ม · หัวข้อถัดไปตามลำดับ"


@pytest.mark.parametrize(
    ("previous", "expected"),
    [
        pytest.param("normal", BASE_FOCUS + " · เวลาเริ่มน้อย ขอย้ายหัวข้อสำคัญน้อยไปท้าย", id="changed"),
        pytest.param("tight", BASE_FOCUS, id="same mode"),
        pytest.param(None, BASE_FOCUS, id="no earlier decision"),
    ],
)
def test_TM18_the_greeting_tells_a_new_mode_once(
    signed_in, fake, repo, store, planner, previous, expected
):
    # AC-9
    store.topics = [topic("ลิมิต", 1, 3)]
    if previous is not None:
        planner.latest = Latest(previous, None)
    exam(repo, DAYS, daily_for(TIGHT_BAND, 1))

    open_room(signed_in, fake)

    decision = only(planner)["decision"]
    assert decision.mode == "tight"
    assert decision.mode_changed is (previous == "normal")
    assert focus(fake) == expected


def test_TM01_a_high_self_rating_gets_a_check_problem(signed_in, fake, repo, store, planner):
    # AC-11 (self-rating-stars.md §2.6)
    stars = CFG.planner.self_rating_check_from_stars
    limit = topic("ลิมิต", 1, 3)
    store.topics = [limit]
    store.rows[limit.id] = progress(
        limit.id,
        CFG.bkt.p_init,
        attempts=0,
        d_max=0,
        level="not_started",
        self_rating=stars,
        self_rated_at=NOW - timedelta(days=1),
    )
    exam(repo, 20)

    open_room(signed_in, fake)

    row = only(planner)
    [plan_topic] = row["inputs"].topics
    assert plan_topic.self_rating_pending == stars
    assert row["decision"].reason_code == "self_rating_check"
    assert chosen(store) == limit.id


def test_TM18_skills_and_their_coverage_go_to_the_planner(signed_in, fake, repo, store, planner):
    # AC-12: one skill at the minimum count, one just under it
    least = CFG.done.min_independent_correct_per_skill
    limit = topic("ลิมิต", 1, 3)
    store.topics = [limit]
    store.skill_counts = {limit.id: 3}
    coverage = {uuid.uuid4(): least, uuid.uuid4(): least - 1}
    store.rows[limit.id] = progress(limit.id, 0.4, d_max=1, skill_coverage=coverage)
    exam(repo, 20)

    open_room(signed_in, fake)

    [plan_topic] = only(planner)["inputs"].topics
    assert (plan_topic.skills_total, plan_topic.skills_covered) == (3, 1)


# --- the next problem ---------------------------------------------------------------------------


@pytest.fixture
def room(signed_in, repo: FakeRoomRepo, fake, store, planner) -> Room:
    session = repo.add_session()
    store.problems.append(factor_problem(session.id))  # LIMIT · difficulty 3
    return Room(signed_in, repo, store, fake, session.id)


def answer_right(room: Room) -> list[tuple[str, Any]]:
    room.script(**RIGHT_ROUND, generate_problem=[generated()])
    return room.say("x^2-49 = (x-7)(x+7)")


def test_TM01_TM18_the_next_problem_keeps_the_mode_of_the_session(room: Room, planner):
    # AC-13: the session opened tight; a full plan today would say normal
    graph = topic("กราฟ", 1, 1)
    factor = topic("แยกตัวประกอบ", 2, 2, topic_id=FACTOR.id)
    limit = topic("ลิมิต", 3, 3, topic_id=LIMIT.id)
    room.problems.topics = [graph, factor, limit]
    assert level_of(0.9995, 5, 3, 3, "tight") == "passed"
    room.problems.rows[LIMIT.id] = progress(LIMIT.id, 0.9995)
    planner.by_session[room.session_id] = Latest("tight", None)  # the row of its opening
    days = (prep_record().exam_date - TODAY).days
    assert 2 * PPS * MPP / (days * CFG.planner.default_daily_minutes) <= TIGHT  # normal today

    answer_right(room)

    decision = planner.recorded[-1]["decision"]
    assert (decision.mode, decision.mode_changed) == ("tight", False)
    assert decision.topic_id == factor.id
    assert room.problems.inserted[-1]["topic_id"] == factor.id


@pytest.mark.parametrize("passed", [False, True])
def test_TM01_the_next_problem_stays_on_the_topic_until_it_passes(room: Room, planner, passed):
    # AC-14
    limit = topic("ลิมิต", 1, 3, topic_id=LIMIT.id)
    factor = topic("แยกตัวประกอบ", 2, 2, topic_id=FACTOR.id)
    room.problems.topics = [limit, factor]
    if passed:
        room.problems.rows[LIMIT.id] = progress(LIMIT.id, 0.9)
        assert level_of(update_mastery(0.9, True, CFG.bkt), 6, 3, 3, "normal") == "passed"
    planner.by_session[room.session_id] = Latest("normal", LIMIT.id)

    answer_right(room)

    decision = planner.recorded[-1]["decision"]
    if passed:
        assert (decision.topic_id, decision.reason_code) == (factor.id, "next_in_order")
    else:
        assert (decision.topic_id, decision.reason_code) == (limit.id, "continue_topic")
    assert room.problems.inserted[-1]["topic_id"] == decision.topic_id


def test_TM18_the_next_problem_comes_without_the_latest_decision(room: Room, planner):
    # AC-15
    room.problems.topics = [topic("ลิมิต", 1, 3, topic_id=LIMIT.id)]
    planner.fail_latest = True

    events = answer_right(room)

    assert "problem" in names(events)
    assert room.problems.inserted


# --- the level written when a problem ends -------------------------------------------------------


@pytest.mark.parametrize("mode_read", ["tight", "down"])
def test_TM18_the_level_is_written_in_the_mode_of_the_session(room: Room, planner, mode_read):
    # AC-16: a ★★ topic passes at the tight difficulty, not at the normal one
    room.problems.topics = [
        topic("ลิมิต", 1, 3, topic_id=LIMIT.id),
        topic("แยกตัวประกอบ", 2, 2, topic_id=FACTOR.id),
    ]
    tight_d = target_difficulty(2, "tight", CFG)
    room.problems.problems[-1] = replace(
        room.problems.problems[-1], topic_id=FACTOR.id, difficulty=tight_d
    )
    room.problems.rows[FACTOR.id] = progress(FACTOR.id, 0.9, d_max=tight_d)
    after = update_mastery(0.9, True, CFG.bkt)
    assert level_of(after, 6, tight_d, 2, "tight") == "passed"
    assert level_of(after, 6, tight_d, 2, "normal") != "passed"
    if mode_read == "tight":
        planner.by_session[room.session_id] = Latest("tight", FACTOR.id)
    else:
        planner.fail_latest = True

    answer_right(room)

    mode = "tight" if mode_read == "tight" else "normal"
    assert room.problems.rows[FACTOR.id]["level"] == level_of(after, 6, tight_d, 2, mode)


# --- the database is down -----------------------------------------------------------------------


def test_TM18_the_room_opens_when_the_decision_cannot_be_saved(
    signed_in, fake, repo, store, planner
):
    # AC-17
    store.topics = [topic("ลิมิต", 1, 3)]
    planner.fail_record = True
    exam(repo, 20)

    events = open_room(signed_in, fake)

    order = [n for i, n in enumerate(names(events)) if i == 0 or n != names(events)[i - 1]]
    assert order == ["session", "progress_card", "token", "problem", "done"]


def test_TM18_without_the_skill_rows_every_topic_has_none(signed_in, fake, repo, store, planner):
    # AC-18
    store.topics = [topic("ลิมิต", 1, 3), topic("กราฟ", 2, 2)]
    store.skill_counts = {t.id: 2 for t in store.topics}
    store.fail_skills = True
    exam(repo, 20)

    events = open_room(signed_in, fake)

    assert [t.skills_total for t in only(planner)["inputs"].topics] == [0, 0]
    assert "problem" in names(events)


@pytest.mark.parametrize("importance", [None, 0])
def test_TM01_no_planner_without_a_topic_that_matters(
    signed_in, fake, repo, store, planner, importance
):
    # AC-19: the room opens as before (room-problems-db §2.2 item 3)
    store.topics = [topic("ลิมิต", 1, importance), topic("กราฟ", 2, importance)]
    exam(repo, 20)

    events = parse_sse(signed_in.post(OPEN).text)

    assert planner.recorded == []
    assert "problem" not in names(events)
    assert names(events)[-1] == "done"


def test_TM18_days_left_is_the_one_on_the_card(signed_in, fake, repo, store, planner):
    # with AC-1: spec §2.1 item 2, days_left is counted like the card (Bangkok)
    store.topics = [topic("ลิมิต", 1, 3)]
    exam(repo, 20)

    events = open_room(signed_in, fake)

    assert only(planner)["inputs"].facts.days_left == event(events, "progress_card")["days_left"]


# --- self-review (Jam ok 2026-12-21) -------------------------------------------------------------


def test_TM18_a_session_keeps_its_own_mode_when_another_session_writes_later(room: Room, planner):
    # AC-20: another tab of the same prep opened later in tight, on another topic
    graph = topic("กราฟ", 1, 1)
    factor = topic("แยกตัวประกอบ", 2, 2, topic_id=FACTOR.id)
    limit = topic("ลิมิต", 3, 3, topic_id=LIMIT.id)
    room.problems.topics = [graph, factor, limit]
    planner.by_session[room.session_id] = Latest("normal", LIMIT.id)
    planner.latest = Latest("tight", factor.id)  # the other session's row, newer
    tight_d = target_difficulty(3, "tight", CFG)
    assert level_of(update_mastery(CFG.bkt.p_init, True, CFG.bkt), 1, tight_d, 3, "normal") != (
        "passed"
    )

    answer_right(room)

    decision = planner.recorded[-1]["decision"]
    assert decision.mode == "normal"
    assert (decision.topic_id, decision.reason_code) == (LIMIT.id, "continue_topic")
    written = room.problems.rows[LIMIT.id]
    assert written["level"] == level_of(written["mastery"], 1, written["d_max"], 3, "normal")


def test_TM18_without_a_row_of_its_own_the_session_plans_afresh(room: Room, planner):
    # AC-21: the opening's record failed; only another session's row exists
    room.problems.topics = [
        topic("ลิมิต", 1, 3, topic_id=LIMIT.id),
        topic("แยกตัวประกอบ", 2, 2, topic_id=FACTOR.id),
    ]
    planner.latest = Latest("tight", FACTOR.id)

    answer_right(room)

    row = planner.recorded[-1]
    assert row["inputs"].previous_mode is None
    assert row["inputs"].facts.current_topic_id is None
    assert row["decision"].mode == "normal"


@pytest.mark.parametrize("missing", ["progress", "skills"])
def test_TM18_a_database_error_at_opening_never_changes_the_mode(
    signed_in, fake, repo, store, planner, monkeypatch, missing
):
    # AC-22: with every row the mode would change; a failed read keeps the previous one
    limit = topic("ลิมิต", 1, 3)
    store.topics = [limit]
    store.skill_counts = {limit.id: 1}
    planner.latest = Latest("tight", None)
    exam(repo, DAYS, daily_for(TIGHT / 2, 1))  # a full read gives normal
    if missing == "progress":

        def down(prep_id):
            raise DbUnavailableError("select topic_progress")

        monkeypatch.setattr(store, "list_progress", down)
    else:
        store.fail_skills = True

    open_room(signed_in, fake)

    decision = only(planner)["decision"]
    assert (decision.mode, decision.mode_changed) == ("tight", False)
    assert focus(fake) == "ลิมิต · ความสำคัญ 3/3 · ยังไม่เริ่ม · หัวข้อถัดไปตามลำดับ"


@pytest.mark.parametrize("previous", ["normal", "tight"])
def test_TM18_the_template_greeting_tells_a_new_mode(
    signed_in, fake, repo, store, planner, previous
):
    # AC-23: open_session fails before its first token
    store.topics = [topic("ลิมิต", 1, 3)]
    planner.latest = Latest(previous, None)
    exam(repo, DAYS, daily_for(TIGHT_BAND, 1))
    script(fake, generate_problem=[generated()], open_session=[RuntimeError("down")])

    events = parse_sse(signed_in.post(OPEN).text)

    assert only(planner)["decision"].mode == "tight"
    [greeting] = [d["text"] for n, d in events if n == "token"]
    template = room_api.expected_greeting(None, DAYS)
    if previous == "normal":
        assert greeting == f"{template} เวลาเริ่มน้อย ขอย้ายหัวข้อสำคัญน้อยไปท้าย"
    else:
        assert greeting == template


# --- self-review, second pass (Jam ok 2026-12-21) ------------------------------------------------


def test_TM01_TM18_a_topic_the_mode_skips_gets_the_difficulty_of_normal(
    signed_in, fake, repo, store, planner
):
    # AC-24: triage leaves no candidate, so the planner takes normal's queue and a ★ topic
    one, two = topic("กราฟ", 1, 1), topic("แยกตัวประกอบ", 2, 2)
    store.topics = [one, two]
    store.rows[two.id] = progress(two.id, 0.5, d_max=1)
    assert level_of(0.5, 5, 1, 2, "triage") not in ("not_started", "weak")
    assert target_difficulty(1, "triage", CFG) is None
    exam(repo, CFG.planner.triage_days_left)

    events = open_room(signed_in, fake)

    assert only(planner)["decision"].mode == "triage"
    assert chosen(store) == one.id
    assert store.inserted[0]["difficulty"] == CFG.done.one_star_final_difficulty
    assert "problem" in names(events)


def test_TM18_a_passed_topic_the_mode_skips_stays_passed(room: Room, planner):
    # AC-25: a ★ topic measured at normal's target inside a triage session
    room.problems.topics = [
        topic("ลิมิต", 1, 3, topic_id=LIMIT.id),
        topic("แยกตัวประกอบ", 2, 1, topic_id=FACTOR.id),
    ]
    one_d = CFG.done.one_star_final_difficulty
    room.problems.problems[-1] = replace(
        room.problems.problems[-1], topic_id=FACTOR.id, difficulty=one_d
    )
    room.problems.rows[FACTOR.id] = progress(FACTOR.id, 0.99, d_max=one_d, level="passed")
    after = update_mastery(0.99, True, CFG.bkt)
    assert level_of(after, 6, one_d, 1, "normal") == "passed"
    assert level_of(after, 6, one_d, 1, "triage") != "passed"
    planner.by_session[room.session_id] = Latest("triage", FACTOR.id)

    answer_right(room)

    assert room.problems.rows[FACTOR.id]["level"] == "passed"


def test_TM18_a_failed_read_in_a_session_records_no_row(room: Room, planner):
    # AC-26: the session's mode stays the one told at the opening
    room.problems.topics = [topic("ลิมิต", 1, 3, topic_id=LIMIT.id)]
    planner.by_session[room.session_id] = Latest("normal", LIMIT.id)
    planner.fail_latest = True

    events = answer_right(room)

    assert "problem" in names(events)
    assert planner.recorded == []


@dataclass
class LoggingPlannerRepo(FakePlannerRepo):
    """Writes "record" into the test's event log when a decision is saved."""

    log: list[str] = field(default_factory=list)

    def record_decision(self, session_id, exam_prep_id, decision, inputs) -> None:
        self.log.append("record")
        super().record_decision(session_id, exam_prep_id, decision, inputs)


def run_opening(fake, repo, store, planner, *, leave_at_token: int | None = None) -> list[str]:
    """Drives `opening_events` and logs each event name; leaves after that many tokens."""
    script(fake, generate_problem=[generated()], open_session=["สวัสดี ลุย กัน"])
    session = repo.add_session()

    async def go() -> None:
        events = room_service.opening_events(
            room_api.gateway_of(fake),
            repo,
            store,
            planner,
            room_api.USER,
            repo.preps[PREP_ID],
            session,
            store.topics,
            DAYS,
            "สวัสดี",
        )
        tokens = 0
        try:
            async for name, _ in events:
                planner.log.append(name)
                tokens += name == "token"
                if leave_at_token is not None and tokens == leave_at_token:
                    return
        finally:
            await events.aclose()

    asyncio.run(go())
    return planner.log


def test_TM18_the_decision_is_saved_after_the_greeting(signed_in, fake, repo, store):
    # AC-27: after the last token of the greeting, before the problem
    store.topics = [topic("ลิมิต", 1, 3)]
    exam(repo, DAYS)
    planner = LoggingPlannerRepo()

    log = run_opening(fake, repo, store, planner)

    assert log.count("token") > 1
    last_token = len(log) - 1 - log[::-1].index("token")
    assert log.index("record") == last_token + 1
    assert log.index("record") < log.index("problem")


def test_TM18_leaving_during_the_greeting_saves_no_decision(signed_in, fake, repo, store):
    # AC-27: the mode change is told again at the next opening
    store.topics = [topic("ลิมิต", 1, 3)]
    exam(repo, DAYS)
    planner = LoggingPlannerRepo()

    run_opening(fake, repo, store, planner, leave_at_token=1)

    assert planner.recorded == []
