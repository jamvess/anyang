"""The room gives review problems of topics due for review (specs/features/planner/review-due.md
§2.3-2.4 · AC-10 to AC-18 · TM-17, TM-02).

No network. The fakes and fixtures of test_planner_room.py (#202) with a problem repository that
also counts the session's review problems; SymPy is real. The clock is fixed by `get_now` (12:00
in Bangkok on TODAY) unless a test sets it. Levels, difficulties, slots and rounds come from
app/domain and the config.

Interfaces these tests expect (to be built by /implement-feature):
- `ProblemRepository.review_problems(session_id) -> int`: the session's `problems` rows with
  `purpose = 'review'`
- the planner gets `next_review_at`, `today` and `review_problems_used` (test_planner_review.py)
- a `review_due` problem is saved with `purpose = 'review'`
"""

import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.clock import get_now
from app.db import planner as planner_db
from app.db.exam_preps import DbUnavailableError
from app.db.room_problems import get_problem_repository
from app.domain.bkt import target_difficulty
from app.domain.spacing import gap
from app.main import app
from app.services.dev_uploads import get_local_mode
from tests.unit import test_planner_room as planner_room
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_planner_room import (
    CFG,
    DAYS,
    FakePlannerRepo,
    Latest,
    PlannerProblemRepo,
    answer_right,
    chosen,
    exam,
    focus,
    level_of,
    only,
    open_room,
    progress,
    topic,
)
from tests.unit.test_room_answers_db import (
    WRONG_ROUND,
    classify,
    factor_problem,
    typed,
)
from tests.unit.test_room_problems_api import FACTOR, LIMIT, OPEN, event, generated, names, script
from tests.unit.test_room_sessions_api import PREP_ID, TODAY, prep_record
from tests.unit.test_topic_progress_db import Room
from tests.unit.test_tutor_reply_stream_api import parse_sse

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in
room = planner_room.room  # uses this file's `store` and `planner`

SLOTS = CFG.spacing.review_slots_at_session_start
HIGH = 0.9995  # a mastery that stays passed after one more answer (checked by level_of)
D3 = target_difficulty(3, "normal", CFG)


# --- fakes --------------------------------------------------------------------------------------


@dataclass
class ReviewProblemRepo(PlannerProblemRepo):
    """test_planner_room's fake that also tells which sessions were counted, or fails."""

    review_reads: list[uuid.UUID] = field(default_factory=list)
    fail_reviews: bool = False

    def review_problems(self, session_id: uuid.UUID) -> int:
        self.review_reads.append(session_id)
        if self.fail_reviews:
            raise DbUnavailableError("select problems")
        return super().review_problems(session_id)


@dataclass
class ReviewPlannerRepo(FakePlannerRepo):
    """test_planner_room's fake with the topic rule of `latest_decision` (AC-19 · self-review ·
    Jam ok 2026-12-22): the topic of a `review_due` row is its `reason_topic_id`, the open topic
    the review came before, and the topic it reviewed (AC-14 · self-review round 2)."""

    def record_decision(self, session_id, exam_prep_id, decision, inputs) -> None:
        super().record_decision(session_id, exam_prep_id, decision, inputs)
        if decision.reason_code == "review_due":
            self.latest = Latest(decision.mode, decision.reason_topic_id, decision.topic_id)
            self.by_session[session_id] = self.latest


@pytest.fixture
def planner(signed_in: TestClient) -> ReviewPlannerRepo:
    decisions = ReviewPlannerRepo()
    app.dependency_overrides[planner_db.get_room_planner_repository] = lambda: decisions
    return decisions


@pytest.fixture
def store(signed_in: TestClient) -> ReviewProblemRepo:
    app.dependency_overrides[get_local_mode] = lambda: False
    problems = ReviewProblemRepo(topics=[])
    app.dependency_overrides[get_problem_repository] = lambda: problems
    return problems


# --- helpers ------------------------------------------------------------------------------------


def passed_row(topic_id: uuid.UUID, due: date | None, step: int = 1) -> dict:
    assert level_of(HIGH, 5, D3, 3, "normal") == "passed"
    return progress(topic_id, HIGH, d_max=D3, level="passed", review_step=step, next_review_at=due)


def review_problem(session_id: uuid.UUID, topic_id: uuid.UUID = LIMIT.id):
    return replace(factor_problem(session_id), id=uuid.uuid4(), topic_id=topic_id, purpose="review")


def in_session_review(room: Room) -> None:
    """The room's open problem is a review of LIMIT; LIMIT and FACTOR are passed and due."""
    room.problems.topics = [
        topic("ลิมิต", 1, 3, topic_id=LIMIT.id),
        topic("แยกตัวประกอบ", 2, 3, topic_id=FACTOR.id),
    ]
    room.problems.problems[-1] = replace(room.problems.problems[-1], purpose="review")
    room.problems.rows[LIMIT.id] = passed_row(LIMIT.id, TODAY)
    room.problems.rows[FACTOR.id] = passed_row(FACTOR.id, TODAY)


LIMIT_WORKING = [r"\lim_{x \to 2} \frac{(x-2)(x+2)}{x-2}", r"= \lim_{x \to 2} (x+2)", "= 4"]
LIMIT_SAID = "lim (x-2)(x+2)/(x-2) = lim (x+2) = 4"


def limit_right() -> dict[str, list]:
    """A right answer with its working to `generated()` (the limit problem)."""
    return {
        "typed_answer": [typed(LIMIT_WORKING)],
        "check_answer": [classify("correct")],
        "explain_check": ["เก่งมาก"],
    }


def new_reviews(store: ReviewProblemRepo) -> list[dict]:
    return [p for p in store.inserted if p["purpose"] == "review"]


# --- opening ------------------------------------------------------------------------------------


def test_TM17_TM02_the_room_opens_on_a_topic_due_for_review(signed_in, fake, repo, store, planner):
    # AC-10
    first, due = topic("ลิมิต", 1, 3), topic("อนุพันธ์", 2, 3)
    store.topics = [first, due]
    store.rows[due.id] = passed_row(due.id, TODAY)
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert chosen(store) == due.id
    assert store.inserted[0]["purpose"] == "review"
    assert store.inserted[0]["difficulty"] == D3
    assert event(events, "problem")["purpose"] == "review"
    assert focus(fake).endswith(" · ถึงรอบทบทวน")
    assert only(planner)["decision"].reason_code == "review_due"


def test_TM17_an_open_practice_problem_is_not_the_review(signed_in, fake, repo, store, planner):
    # AC-11 (a): a new review problem; the practice one stays open
    due = topic("อนุพันธ์", 1, 3)
    store.topics = [due]
    store.rows[due.id] = passed_row(due.id, TODAY)
    left = replace(factor_problem(uuid.uuid4()), topic_id=due.id, purpose="practice")
    store.problems.append(left)
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert [p["purpose"] for p in store.inserted] == ["review"]
    assert event(events, "problem")["problem_id"] != str(left.id)
    # closed once the review is saved (self-review · Jam ok 2026-12-22)
    assert left.id in store.ended


def test_TM17_an_open_review_problem_is_given_again(signed_in, fake, repo, store, planner):
    # AC-11 (b): the user left in the middle of a review
    due = topic("อนุพันธ์", 1, 3)
    store.topics = [due]
    store.rows[due.id] = passed_row(due.id, TODAY)
    left = review_problem(uuid.uuid4(), due.id)
    store.problems.append(left)
    exam(repo, DAYS)

    events = open_room(signed_in, fake)

    assert store.inserted == []
    assert event(events, "problem")["problem_id"] == str(left.id)


@pytest.mark.parametrize(
    ("due", "reason"),
    [(date(2027, 1, 2), "review_due"), (date(2027, 1, 3), "next_in_order")],
    ids=["today in Bangkok", "tomorrow in Bangkok"],
)
def test_TM17_the_day_is_counted_in_bangkok(signed_in, fake, repo, store, planner, due, reason):
    # AC-15: 17:30 UTC on 1 Jan is 00:30 on 2 Jan in Bangkok
    app.dependency_overrides[get_now] = lambda: datetime(2027, 1, 1, 17, 30, tzinfo=UTC)
    first, later = topic("ลิมิต", 1, 3), topic("อนุพันธ์", 2, 3)
    store.topics = [first, later]
    store.rows[later.id] = passed_row(later.id, due)
    repo.preps[PREP_ID] = prep_record(exam_date=date(2027, 1, 31))

    open_room(signed_in, fake)

    assert only(planner)["decision"].reason_code == reason


def test_TM17_a_review_that_cannot_be_made_opens_without_a_problem(
    signed_in, fake, repo, store, planner
):
    # AC-18: generate_problem fails every try
    due = topic("อนุพันธ์", 1, 3)
    store.topics = [due]
    store.rows[due.id] = passed_row(due.id, TODAY)
    exam(repo, DAYS)
    tries = 1 + CFG.checker.max_generate_retries
    script(fake, generate_problem=[RuntimeError("down")] * tries, open_session=["สวัสดี"])

    events = parse_sse(signed_in.post(OPEN).text)

    assert "problem" not in names(events)
    assert store.inserted == []
    assert only(planner)["decision"].reason_code == "review_due"


# --- the next problem in the session -------------------------------------------------------------


def test_TM17_a_right_review_moves_to_the_next_topic_due(room: Room, planner):
    # AC-12
    assert SLOTS >= 2
    in_session_review(room)

    answer_right(room)

    [made] = new_reviews(room.problems)
    assert made["topic_id"] == FACTOR.id
    assert planner.recorded[-1]["decision"].reason_code == "review_due"
    assert room.problems.review_reads == [room.session_id]


def test_TM17_no_review_once_the_session_used_its_slots(room: Room, planner):
    # AC-13: the session already has SLOTS review problems (the open one is the last)
    in_session_review(room)
    for _ in range(SLOTS - 1):
        done = review_problem(room.session_id)
        room.problems.problems.insert(0, done)
        room.problems.answered.add(done.id)

    answer_right(room)

    assert new_reviews(room.problems) == []
    assert planner.recorded[-1]["decision"].reason_code != "review_due"


def test_TM17_a_wrong_review_continues_the_topic(room: Room, planner):
    # AC-14: only LIMIT is due; the wrong review brings it down (#201) and it is finished next.
    # The session's row is the review_due row of LIMIT, with no open topic before it (round 2).
    in_session_review(room)
    room.problems.rows[FACTOR.id] = passed_row(FACTOR.id, None, step=0)
    planner.by_session[room.session_id] = Latest("normal", None, LIMIT.id)
    room.script(**WRONG_ROUND, generate_problem=[generated()])

    room.say("(x-7)(x-7)")

    assert room.problems.rows[LIMIT.id]["level"] != "passed"
    decision = planner.recorded[-1]["decision"]
    assert (decision.topic_id, decision.reason_code) == (LIMIT.id, "continue_topic")
    assert new_reviews(room.problems) == []
    assert room.problems.inserted[-1]["purpose"] != "review"


def test_TM17_no_review_when_the_session_count_cannot_be_read(room: Room, planner):
    # AC-16
    in_session_review(room)
    room.problems.fail_reviews = True

    events = answer_right(room)

    assert planner.recorded[-1]["decision"].reason_code != "review_due"
    assert new_reviews(room.problems) == []
    assert "problem" in names(events)
    assert names(events)[-1] == "done"


def test_TM17_the_review_the_room_made_sets_the_next_round(room: Room, planner):
    # AC-17: the room's review problem of FACTOR, answered right, books round 2 (#201)
    in_session_review(room)
    answer_right(room)  # LIMIT's review; the next problem is FACTOR's review (AC-12)
    assert new_reviews(room.problems)[0]["topic_id"] == FACTOR.id
    # With its working: a bare "4" is asked for working and not counted (Jam ok 2026-12-21).
    room.script(**limit_right(), generate_problem=[generated()])

    room.say(LIMIT_SAID)

    row = room.problems.rows[FACTOR.id]
    assert row["review_step"] == 2
    assert row["next_review_at"] == TODAY + timedelta(days=gap(2, CFG.spacing))


# --- self-review (Jam ok 2026-12-22) -------------------------------------------------------------


def test_TM17_TM01_after_the_review_the_open_topic_is_finished(
    signed_in, fake, repo, store, planner
):
    # AC-19: B was open from the last session and is not first in order
    first, due, open_one = topic("ลิมิต", 1, 3), topic("อนุพันธ์", 2, 3), topic("กราฟ", 3, 3)
    store.topics = [first, due, open_one]
    store.rows[due.id] = passed_row(due.id, TODAY)
    store.rows[open_one.id] = progress(open_one.id, 0.6, d_max=3)
    assert level_of(0.6, 5, 3, 3, "normal") == "developing"
    planner.latest = Latest("normal", open_one.id)
    exam(repo, DAYS)
    events = open_room(signed_in, fake)
    assert planner.recorded[-1]["decision"].reason_code == "review_due"
    session_id = uuid.UUID(events[0][1]["session_id"])
    script(fake, **limit_right(), generate_problem=[generated()])

    room_api.send(signed_in, session_id, LIMIT_SAID)

    decision = planner.recorded[-1]["decision"]
    assert (decision.topic_id, decision.reason_code) == (open_one.id, "continue_topic")


def test_TM17_no_problem_waits_that_was_not_shown(signed_in, fake, repo, store, planner):
    # AC-20: P1 is closed when the review is saved; after the review no next problem can be made
    due = topic("อนุพันธ์", 1, 3)
    store.topics = [due]
    store.rows[due.id] = passed_row(due.id, TODAY)
    left = replace(factor_problem(uuid.uuid4()), topic_id=due.id, purpose="practice")
    store.problems.append(left)
    exam(repo, DAYS)
    events = open_room(signed_in, fake)
    session_id = uuid.UUID(events[0][1]["session_id"])
    tries = 1 + CFG.checker.max_generate_retries
    script(fake, **limit_right(), generate_problem=[RuntimeError("down")] * tries)

    room_api.send(signed_in, session_id, LIMIT_SAID)

    assert left.id in store.ended
    assert store.session_problem(session_id) is None


def test_TM17_a_review_that_cannot_be_made_still_closes_the_left_problem(
    signed_in, fake, repo, store, planner
):
    # AC-21: P1 is not shown when the review cannot be made, so it is closed too (round 2)
    due = topic("อนุพันธ์", 1, 3)
    store.topics = [due]
    store.rows[due.id] = passed_row(due.id, TODAY)
    left = replace(factor_problem(uuid.uuid4()), topic_id=due.id, purpose="practice")
    store.problems.append(left)
    exam(repo, DAYS)
    tries = 1 + CFG.checker.max_generate_retries
    script(fake, generate_problem=[RuntimeError("down")] * tries, open_session=["สวัสดี"])

    events = parse_sse(signed_in.post(OPEN).text)
    session_id = uuid.UUID(events[0][1]["session_id"])

    assert "problem" not in names(events)
    assert left.id in store.ended
    assert store.session_problem(session_id) is None
