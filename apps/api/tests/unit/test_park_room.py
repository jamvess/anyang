"""Park in the tutor room on the database (specs/features/tutor/park-return.md §2.2-2.4 · AC-14
to AC-16, AC-18 to AC-21 · TM-19, SM-02).

No network. The fakes of test_stage_room.py: the progress rows carry the stage columns into
`list_progress` (spec §2.2 item 1), and the planner repository gives `session_starts` from
``starts`` (the sessions of the prep, started at these times). The clock is fixed by `get_now`;
the room's session started at NOW, so a topic parked at NOW was parked in this session. `N` is
`park.return_after_sessions` from the config.

Interfaces these tests expect (to be built by /implement-feature):
- `ProgressFacts.stage`, `parked_reason`, `parked_at` from `list_progress`
- `PlannerRepository.session_starts(exam_prep_id, since) -> list[datetime]` (started after since)
- `PlanTopic.parked_sessions`, `parked_for_prerequisite` in the recorded inputs
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import planner as planner_db
from app.db.exam_preps import DbUnavailableError
from app.db.room_problems import ProgressFacts, get_problem_repository
from app.main import app
from app.services.dev_uploads import get_local_mode
from tests.unit import test_planner_room as planner_room
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_planner_room import CFG, DAYS, Latest, exam, open_room, progress, topic
from tests.unit.test_room_answers_db import WRONG, classify, typed
from tests.unit.test_room_problems_api import FACTOR, LIMIT, P_INIT, generated, names
from tests.unit.test_room_sessions_api import NOW
from tests.unit.test_stage_room import (
    MAX_FAILS,
    MAX_TODAY,
    StagePlannerRepo,
    StageProblemRepo,
    answer_right,
    answer_wrong,
    factor_topic,
    in_topic,
    last_stage,
    new_problem,
    skill,
    stage,
)
from tests.unit.test_topic_progress_db import Room

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in
room = planner_room.room  # uses this file's `store` and `planner`

N = CFG.park.return_after_sessions
YESTERDAY = NOW - timedelta(days=1)


# --- fakes --------------------------------------------------------------------------------------


@dataclass
class ParkPlannerRepo(StagePlannerRepo):
    """test_stage_room's fake that also tells which topics' stages were read, how often the
    sessions were read, and can fail that read."""

    starts: list[datetime] = field(default_factory=lambda: [NOW])
    fail_starts: bool = False
    starts_calls: int = 0
    stage_reads: list[uuid.UUID] = field(default_factory=list)

    def topic_stage(self, topic_id: uuid.UUID):
        self.stage_reads.append(topic_id)
        return super().topic_stage(topic_id)

    def session_starts(self, exam_prep_id: uuid.UUID, since: datetime) -> list[datetime]:
        self.starts_calls += 1
        if self.fail_starts:
            raise DbUnavailableError("select tutor_sessions")
        return [s for s in self.starts if s > since]


@dataclass
class ParkProblemRepo(StageProblemRepo):
    """test_stage_room's fake whose `list_progress` can fail (AC-25 · self-review)."""

    fail_list_progress: bool = False

    def list_progress(self, prep_id: uuid.UUID) -> list[ProgressFacts]:
        if self.fail_list_progress:
            raise DbUnavailableError("select topic_progress")
        return super().list_progress(prep_id)


@pytest.fixture
def store(signed_in: TestClient) -> ParkProblemRepo:
    app.dependency_overrides[get_local_mode] = lambda: False
    problems = ParkProblemRepo(topics=[])
    app.dependency_overrides[get_problem_repository] = lambda: problems
    return problems


@pytest.fixture
def planner(signed_in: TestClient, store: StageProblemRepo) -> ParkPlannerRepo:
    decisions = ParkPlannerRepo(rows=store.rows)
    app.dependency_overrides[planner_db.get_room_planner_repository] = lambda: decisions
    return decisions


# --- helpers ------------------------------------------------------------------------------------


def parked(rows: dict, topic_id: uuid.UUID, at: datetime, reason: str = "fail_streak") -> None:
    stage(rows, topic_id, "park", MAX_FAILS, parked_reason=reason, parked_at=at)


def sessions_since_yesterday(count: int) -> list[datetime]:
    """``count`` sessions of the prep started after YESTERDAY (the last one at NOW)."""
    return [NOW - timedelta(minutes=k) for k in range(count)]


def last_decision(planner: ParkPlannerRepo):
    return planner.recorded[-1]["decision"]


def planned(planner: ParkPlannerRepo, topic_id: uuid.UUID):
    [found] = [t for t in planner.recorded[-1]["inputs"].topics if t.id == topic_id]
    return found


def answer_wrong_for_a_prerequisite(room: Room) -> list[tuple[str, Any]]:
    room.script(
        typed_answer=[typed(WRONG)],
        check_answer=[classify("incorrect", "prerequisite", 2)],
        explain_check=["ต้องใช้พื้นฐานก่อน"],
        generate_problem=[generated()],
    )
    return room.say("x^2-49 = (x-7)(x-7)")


def limit_last(order: int = 3, prereqs: tuple[uuid.UUID, ...] = ()):
    """LIMIT after FACTOR in the agreed order, so only a Park rule takes it first."""
    return topic("ลิมิต", order, 3, prereqs=prereqs, topic_id=LIMIT.id)


# --- in the session ------------------------------------------------------------------------------


def test_TM19_a_topic_parked_in_this_session_waits(room: Room, planner):
    # AC-14
    a = skill("A", 2)
    in_topic(room, planner, a, purpose="verify")
    stage(room.problems.rows, LIMIT.id, "verify", fail_streak=MAX_FAILS - 1)

    answer_wrong(room)

    assert (last_stage(planner)["stage"], last_stage(planner)["park_reason"]) == (
        "park",
        "fail_streak",
    )
    assert new_problem(room)["topic_id"] == FACTOR.id
    assert planned(planner, LIMIT.id).parked_sessions == 0


def test_TM19_SM02_a_park_on_a_prerequisite_error_goes_to_the_prerequisite(room: Room, planner):
    # AC-16: LIMIT needs FUNCTION (★★, not started, last in order); FACTOR is next in order
    function = topic("ฟังก์ชัน", 4, 2)
    a = skill("A", 2)
    in_topic(room, planner, a, purpose="verify")
    room.problems.topics = [topic("ลิมิต", 1, 3, (function.id,), LIMIT.id), factor_topic(), function]
    stage(room.problems.rows, LIMIT.id, "verify", fail_streak=MAX_FAILS - 1)

    answer_wrong_for_a_prerequisite(room)

    saved = last_stage(planner)
    assert (saved["stage"], saved["park_reason"]) == ("park", "prerequisite")
    assert new_problem(room)["topic_id"] == function.id
    decision = last_decision(planner)
    assert (decision.reason_code, decision.reason_topic_id) == ("park_prerequisite", LIMIT.id)
    assert planned(planner, LIMIT.id).parked_for_prerequisite is True


def test_TM19_no_next_problem_when_every_topic_waits(room: Room, planner):
    # AC-19: LIMIT is the only topic
    a = skill("A", 2)
    in_topic(room, planner, a, purpose="verify")
    room.problems.topics = [topic("ลิมิต", 1, 3, topic_id=LIMIT.id)]
    stage(room.problems.rows, LIMIT.id, "verify", fail_streak=MAX_FAILS - 1)
    before = len(room.problems.inserted)

    answer_wrong(room)

    assert len(room.problems.inserted) == before
    decision = last_decision(planner)
    assert (decision.topic_id, decision.reason_code) == (None, "all_parked")


# --- the next session ----------------------------------------------------------------------------


def test_TM19_a_parked_topic_comes_back_in_a_later_session_with_a_probe(
    signed_in, fake, repo, store, planner
):
    # AC-15: N sessions started after the Park, this one included
    store.topics = [factor_topic(), limit_last()]
    store.skills = {LIMIT.id: [skill("A", 1)]}
    parked(store.rows, LIMIT.id, YESTERDAY)
    planner.starts = sessions_since_yesterday(N)
    exam(repo, DAYS)

    open_room(signed_in, fake)

    decision = last_decision(planner)
    assert (decision.topic_id, decision.reason_code) == (LIMIT.id, "park_return")
    made = store.inserted[0]
    assert (made["topic_id"], made["purpose"]) == (LIMIT.id, "probe")
    assert last_stage(planner) == {
        "exam_prep_id": room_api.PREP_ID,
        "topic_id": LIMIT.id,
        "stage": "probe",
        "fail_streak": 0,
        "park_reason": None,
    }


@pytest.mark.parametrize(("count", "back"), [(N - 1, False), (N, True)], ids=["N-1", "N"])
def test_TM19_the_room_counts_the_sessions_since_the_park(
    signed_in, fake, repo, store, planner, count, back
):
    # AC-15 · AC-2 through the room
    store.topics = [factor_topic(), limit_last()]
    parked(store.rows, LIMIT.id, YESTERDAY)
    planner.starts = sessions_since_yesterday(count)
    exam(repo, DAYS)

    open_room(signed_in, fake)

    assert planned(planner, LIMIT.id).parked_sessions == count
    assert store.inserted[0]["topic_id"] == (LIMIT.id if back else FACTOR.id)


def test_TM19_sessions_that_cannot_be_read_keep_parked_topics_waiting(
    signed_in, fake, repo, store, planner
):
    # AC-18: LIMIT would come back; the read fails, so FACTOR is chosen
    store.topics = [factor_topic(), limit_last()]
    parked(store.rows, LIMIT.id, YESTERDAY)
    planner.fail_starts = True
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert last_decision(planner).reason_code != "park_return"
    assert store.inserted[0]["topic_id"] == FACTOR.id
    assert "problem" in names(events)


def test_TM19_the_room_opens_without_a_problem_when_every_topic_waits(
    signed_in, fake, repo, store, planner
):
    # AC-19: only N - 1 sessions since the Park
    store.topics = [limit_last(1)]
    parked(store.rows, LIMIT.id, YESTERDAY)
    planner.starts = sessions_since_yesterday(N - 1)
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert "problem" not in names(events)
    assert store.inserted == []
    assert last_decision(planner).reason_code == "all_parked"


def test_TM19_a_returned_topic_with_its_problems_of_today_parks_again(
    signed_in, fake, repo, store, planner
):
    # AC-20: back after N sessions, but its first skill had its problems today
    b = skill("B", 2)
    store.topics = [factor_topic(), limit_last()]
    store.skills = {LIMIT.id: [b]}
    parked(store.rows, LIMIT.id, YESTERDAY)
    planner.starts = sessions_since_yesterday(N)
    planner.counts[LIMIT.id] = {b.id: MAX_TODAY}
    exam(repo, DAYS)

    open_room(signed_in, fake)

    saved = last_stage(planner)
    assert (saved["stage"], saved["park_reason"]) == ("park", "too_many_today")
    assert store.inserted[0]["topic_id"] == FACTOR.id


# --- reads ---------------------------------------------------------------------------------------


def test_TM19_the_next_problem_reads_no_stage_of_other_topics(room: Room, planner):
    # AC-21: FACTOR and a third topic have rows; none is parked
    a, b = skill("A", 2), skill("B", 1)
    in_topic(room, planner, a, b)
    graph = topic("กราฟ", 3, 2)
    room.problems.topics = [*room.problems.topics, graph]
    room.problems.rows[FACTOR.id] = progress(FACTOR.id, P_INIT, attempts=1, d_max=1)
    room.problems.rows[graph.id] = progress(graph.id, P_INIT, attempts=1, d_max=1)

    answer_right(room)

    assert new_problem(room)["topic_id"] == LIMIT.id
    assert set(planner.stage_reads) == {LIMIT.id}
    assert planner.starts_calls == 0


def test_TM19_the_sessions_are_read_once_per_choice(room: Room, planner):
    # AC-21: a parked topic is in the prep
    a, b = skill("A", 2), skill("B", 1)
    in_topic(room, planner, a, b)
    graph = topic("กราฟ", 3, 2)
    room.problems.topics = [*room.problems.topics, graph]
    parked(room.problems.rows, graph.id, YESTERDAY)
    planner.by_session[room.session_id] = Latest("normal", LIMIT.id)

    answer_right(room)

    assert 1 <= planner.starts_calls <= len(planner.recorded)


def test_TM19_a_park_the_planner_did_not_see_is_kept(signed_in, fake, repo, store, planner):
    # AC-25 (self-review): the progress rows cannot be read at the opening, so the planner takes
    # LIMIT by its order; its stage says park, so the room skips it and keeps the Park
    store.topics = [topic("ลิมิต", 1, 3, topic_id=LIMIT.id), factor_topic()]
    parked(store.rows, LIMIT.id, YESTERDAY, reason="prerequisite")
    store.fail_list_progress = True
    exam(repo, DAYS)

    open_room(signed_in, fake)

    assert store.inserted[0]["topic_id"] == FACTOR.id
    assert [s for s in planner.saved_stages if s["topic_id"] == LIMIT.id] == []
    assert store.rows[LIMIT.id]["parked_reason"] == "prerequisite"
