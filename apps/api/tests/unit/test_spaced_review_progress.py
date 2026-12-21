"""Review rounds written to topic_progress when a problem ends
(specs/features/planner/spaced-review.md §2.2-§2.3 · AC-7 to AC-22).

No network. The fakes of topic-progress-db (#132 + `topic_progress` rows) with the two columns
`review_step` and `next_review_at`; SymPy is real. The clock is fixed by `get_now` (12:00 in
Bangkok on TODAY, see test_room_sessions_api.py); the exam date is the prep's. Expected days use
the formula of the spec with the values of config/learning.yaml, and every expected level comes
from app/domain/bkt.py, so each test first checks the level its case needs.

Interfaces these tests expect (to be built by /implement-feature):
- `ProgressFacts` gains `review_step: int = 0` and `next_review_at: date | None = None`
- `save_topic_progress(**fields)` gets `review_step` and `next_review_at` in every write
- the room state on the database reads the prep's `exam_date` (`RoomRepository.get_prep`) and
  takes today from `get_now` in Bangkok
"""

import json
import math
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from app.clock import get_now
from app.db.exam_preps import DbUnavailableError
from app.db.room_problems import ProgressFacts, get_problem_repository
from app.domain.bkt import unproven_cap, update_mastery
from app.main import app
from app.services import room_db_state
from app.services.dev_uploads import get_local_mode
from app.settings import get_settings
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_room_answers_db import (
    RIGHT_ROUND,
    WRONG_ROUND,
    factor_problem,
)
from tests.unit.test_room_problems_api import LIMIT, generated
from tests.unit.test_room_sessions_api import PREP_ID, TODAY, USER, FakeRoomRepo, prep_record
from tests.unit.test_topic_progress_db import (
    CFG,
    ProgressProblemRepo,
    Room,
    expected_level,
)

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in

SPACING = CFG.spacing
HIGH = 0.9995  # a passed topic: one wrong answer leaves it passed by the formula (spec §10 item 1)
CAP = unproven_cap(CFG)  # where a wrong review caps mastery (spec §2.2 item 2)
PASSED_ROW = {"attempts_n": 5, "correct_n": 5, "d_max": 3}
GIVE_UP_ROUND = {
    "typed_answer": [json.dumps({"is_answer": False, "lines": [], "give_up": True})],
    "explain_check": ["ไม่เป็นไร"],
}


def gap_days(k: int) -> int:
    """spec §2.1 item 1, from the config."""
    return math.floor(SPACING.first_gap_days * SPACING.growth_factor ** (k - 1) + 0.5)


@dataclass
class ReviewProblemRepo(ProgressProblemRepo):
    """topic-progress-db's fake that also keeps the two review columns."""

    @staticmethod
    def _facts(row: dict[str, Any]) -> ProgressFacts:
        return ProgressFacts(
            topic_id=row["topic_id"],
            mastery=row["mastery"],
            attempts_n=row["attempts_n"],
            level=row["level"],
            d_max=row["d_max"],
            correct_n=row["correct_n"],
            review_step=row.get("review_step", 0),
            next_review_at=row.get("next_review_at"),
        )


@pytest.fixture
def room(signed_in, repo: FakeRoomRepo, fake) -> Room:
    app.dependency_overrides[get_local_mode] = lambda: False
    problems = ReviewProblemRepo()
    app.dependency_overrides[get_problem_repository] = lambda: problems
    session = repo.add_session()
    return Room(signed_in, repo, problems, fake, session.id)


def exam_in(room: Room, days: int, today: date = TODAY) -> None:
    room.repo.preps[PREP_ID] = prep_record(exam_date=today + timedelta(days=days))


def open_problem(room: Room, purpose: str) -> None:
    """The open problem of the session: LIMIT, difficulty 3 (factor_problem of #132)."""
    room.problems.problems.append(replace(factor_problem(room.session_id), purpose=purpose))


def seed(room: Room, mastery: float, level: str, step: int = 0, on: date | None = None) -> None:
    room.problems.rows[LIMIT.id] = {
        "topic_id": LIMIT.id,
        "mastery": mastery,
        "level": level,
        "review_step": step,
        "next_review_at": on,
        **PASSED_ROW,
    }


def after(mastery: float, correct: bool) -> str:
    """The level the formula gives after one more counted attempt at difficulty 3."""
    return expected_level(
        update_mastery(mastery, correct, CFG.bkt), PASSED_ROW["attempts_n"] + 1, 3
    )


def answer_right(room: Room) -> None:
    room.script(**RIGHT_ROUND, generate_problem=[generated()])
    room.say("x^2-49 = (x-7)(x+7)")


def answer_wrong(room: Room) -> None:
    # not local: the first wrong answer gets the solution and the problem ends (AM-07)
    room.script(**WRONG_ROUND, generate_problem=[generated()])
    room.say("(x-7)(x-7)")


def row(room: Room) -> dict[str, Any]:
    found = room.problems.rows.get(LIMIT.id)
    assert found is not None
    return found


def schedule(room: Room) -> tuple[int, date | None]:
    r = row(room)
    return r["review_step"], r["next_review_at"]


def without_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    """A test config with reset_on_wrong = false (AC-19, AC-21)."""
    settings = get_settings()
    spacing = settings.learning.spacing.model_copy(update={"reset_on_wrong": False})
    learning = settings.learning.model_copy(update={"spacing": spacing})
    changed = settings.model_copy(update={"learning": learning})
    monkeypatch.setattr(room_db_state, "get_settings", lambda: changed)


def prep_unavailable(room: Room, monkeypatch: pytest.MonkeyPatch, failure: str) -> None:
    """The prep cannot be read: gone, or the database is down (AC-17, AC-22)."""
    if failure == "missing":
        room.repo.preps.pop(PREP_ID)
        return

    def down(prep_id):
        raise DbUnavailableError("select exam_preps")

    monkeypatch.setattr(room.repo, "get_prep", down)


# --- a topic passes ------------------------------------------------------------------------------


def test_TM17_a_topic_that_passes_gets_its_first_round(room: Room):
    # AC-7
    before = 0.9
    assert after(before, True) == "passed"
    seed(room, before, "developing")
    exam_in(room, 30)
    open_problem(room, "probe")

    answer_right(room)

    assert row(room)["level"] == "passed"
    assert schedule(room) == (1, TODAY + timedelta(days=gap_days(1)))


def test_TM17_a_topic_that_passes_again_after_a_wrong_review_starts_over(room: Room):
    # AC-11: a wrong review left the cap (AC-10); one right answer is not enough, the second passes
    assert after(CAP, True) != "passed"
    before = update_mastery(CAP, True, CFG.bkt)
    assert after(before, True) == "passed"
    seed(room, before, "developing")
    exam_in(room, 20)
    open_problem(room, "practice")

    answer_right(room)

    assert row(room)["level"] == "passed"
    assert schedule(room) == (1, TODAY + timedelta(days=gap_days(1)))


def test_TM17_the_day_is_counted_in_bangkok(room: Room):
    # AC-18: 17:30 UTC on 1 Jan is 00:30 on 2 Jan in Bangkok
    app.dependency_overrides[get_now] = lambda: datetime(2027, 1, 1, 17, 30, tzinfo=UTC)
    before = 0.9
    assert after(before, True) == "passed"
    seed(room, before, "developing")
    room.repo.preps[PREP_ID] = prep_record(exam_date=date(2027, 1, 31))
    open_problem(room, "probe")

    answer_right(room)

    assert schedule(room) == (1, date(2027, 1, 2) + timedelta(days=gap_days(1)))


# --- a review problem ----------------------------------------------------------------------------


def test_TM17_a_right_review_sets_the_next_round(room: Room):
    # AC-8: days_left 29 on the review day, gap(2) fits under the ratio
    seed(room, HIGH, "passed", step=1, on=TODAY)
    exam_in(room, 29)
    assert gap_days(2) <= SPACING.max_gap_ratio_of_days_left * 29
    open_problem(room, "review")

    answer_right(room)

    assert row(room)["level"] == "passed"
    assert schedule(room) == (2, TODAY + timedelta(days=gap_days(2)))


def test_TM17_a_right_review_stops_when_the_next_gap_is_over_the_ratio(room: Room):
    # AC-9: days_left 26, gap(3) is over the ratio → no round, Final mode reviews it
    seed(room, HIGH, "passed", step=2, on=TODAY)
    exam_in(room, 26)
    assert gap_days(3) > max(SPACING.min_gap_days, SPACING.max_gap_ratio_of_days_left * 26)
    open_problem(room, "review")

    answer_right(room)

    assert row(room)["level"] == "passed"
    assert schedule(room) == (0, None)


def test_TM17_a_wrong_review_brings_the_level_down_and_resets_the_rounds(room: Room):
    # AC-10: BKT alone still says passed; the wrong review caps mastery, the formula says developing
    assert SPACING.reset_on_wrong
    assert after(HIGH, False) == "passed"
    seed(room, HIGH, "passed", step=2, on=TODAY)
    exam_in(room, 20)
    open_problem(room, "review")

    answer_wrong(room)

    assert row(room)["mastery"] == pytest.approx(min(update_mastery(HIGH, False, CFG.bkt), CAP))
    assert row(room)["level"] == "developing"
    assert schedule(room) == (0, None)


def test_TM17_a_wrong_review_never_raises_the_level(room: Room):
    # AC-20: the formula already says weak; capping mastery leaves it weak, not developing
    before = 0.6
    assert after(before, False) == "weak"
    seed(room, before, "passed", step=1, on=TODAY)
    exam_in(room, 20)
    open_problem(room, "review")

    answer_wrong(room)

    assert row(room)["mastery"] == pytest.approx(update_mastery(before, False, CFG.bkt))
    assert row(room)["level"] == "weak"
    assert schedule(room) == (0, None)


def test_TM17_giving_up_on_a_review_counts_as_wrong(room: Room):
    # AC-12
    seed(room, HIGH, "passed", step=1, on=TODAY)
    exam_in(room, 20)
    open_problem(room, "review")
    room.script(**GIVE_UP_ROUND, generate_problem=[generated()])

    room.say("ไม่ได้จริงๆ")

    assert row(room)["level"] == "developing"
    assert schedule(room) == (0, None)


def test_TM17_without_reset_on_wrong_a_wrong_review_repeats_its_round(
    room: Room, monkeypatch: pytest.MonkeyPatch
):
    # AC-19: reset_on_wrong = false in a test config → level as computed, round k again from today
    without_reset(monkeypatch)
    assert after(HIGH, False) == "passed"
    seed(room, HIGH, "passed", step=2, on=TODAY)
    exam_in(room, 29)
    open_problem(room, "review")

    answer_wrong(room)

    assert row(room)["level"] == "passed"
    assert schedule(room) == (2, TODAY + timedelta(days=gap_days(2)))


def test_TM17_without_reset_on_wrong_a_review_that_drops_the_level_loses_its_round(
    room: Room, monkeypatch: pytest.MonkeyPatch
):
    # AC-21: no cap, but the formula itself drops it below passed → no round
    without_reset(monkeypatch)
    before = 0.96
    assert after(before, False) != "passed"
    seed(room, before, "passed", step=1, on=TODAY)
    exam_in(room, 29)
    open_problem(room, "review")

    answer_wrong(room)

    assert row(room)["mastery"] == pytest.approx(update_mastery(before, False, CFG.bkt))
    assert row(room)["level"] == after(before, False)
    assert schedule(room) == (0, None)


# --- other problems leave the rounds alone -------------------------------------------------------


def test_TM17_a_passed_topic_answered_outside_review_keeps_its_round(room: Room):
    # AC-13: e.g. practice in Final mode
    later = TODAY + timedelta(days=3)
    seed(room, HIGH, "passed", step=2, on=later)
    exam_in(room, 20)
    open_problem(room, "practice")

    answer_right(room)

    assert row(room)["attempts_n"] == PASSED_ROW["attempts_n"] + 1  # written, not skipped
    assert row(room)["level"] == "passed"
    assert schedule(room) == (2, later)


def test_TM17_a_topic_that_falls_out_of_passed_loses_its_round(room: Room):
    # AC-14: not a review problem, and the formula drops it below passed
    before = 0.96
    assert after(before, False) != "passed"
    seed(room, before, "passed", step=1, on=TODAY + timedelta(days=1))
    exam_in(room, 20)
    open_problem(room, "practice")

    answer_wrong(room)

    assert row(room)["level"] == after(before, False)
    assert schedule(room) == (0, None)


def test_TM17_a_topic_not_passed_yet_has_no_round(room: Room):
    # AC-15: a new row, one right answer from p_init is not passed
    exam_in(room, 20)
    open_problem(room, "probe")

    answer_right(room)

    assert row(room)["level"] != "passed"
    assert schedule(room) == (0, None)


def test_TM17_an_attempt_that_does_not_count_changes_no_round(room: Room):
    # AC-16: right but no working → ask_working, nothing counted, nothing written
    seed(room, HIGH, "passed", step=1, on=TODAY)
    exam_in(room, 20)
    open_problem(room, "review")
    room.script(
        typed_answer=[json.dumps({"is_answer": True, "lines": ["(x-7)(x+7)"]})],
        check_answer=[
            json.dumps(
                {
                    "error_type": None,
                    "evidence": "",
                    "method": "doc",
                    "verdict": "correct",
                    "first_wrong_line": None,
                    "confidence": 0.9,
                }
            )
        ],
        explain_check=["ส่งวิธีทำมาด้วยนะ"],
    )

    room.say("(x-7)(x+7)")

    assert row(room)["attempts_n"] == PASSED_ROW["attempts_n"]
    assert schedule(room) == (1, TODAY)


@pytest.mark.parametrize("failure", ["down", "missing"])
def test_TM17_without_the_exam_date_the_rounds_stay_and_bkt_is_written(
    room: Room, monkeypatch: pytest.MonkeyPatch, failure: str
):
    # AC-17: the prep cannot be read → BKT as usual, rounds as they were, the stream ends normally
    before = 0.9
    seed(room, before, "developing", step=0, on=None)
    assert after(before, True) == "passed"
    open_problem(room, "probe")
    prep_unavailable(room, monkeypatch, failure)
    room.script(**RIGHT_ROUND, generate_problem=[generated()])

    events = room.say("x^2-49 = (x-7)(x+7)")

    assert events[-1][0] == "done"
    assert row(room)["mastery"] == pytest.approx(update_mastery(before, True, CFG.bkt))
    assert schedule(room) == (0, None)


@pytest.mark.parametrize("failure", ["down", "missing"])
@pytest.mark.parametrize("case", ["wrong_review", "drop"])
def test_TM17_without_the_exam_date_a_topic_that_is_no_longer_passed_loses_its_round(
    room: Room, monkeypatch: pytest.MonkeyPatch, failure: str, case: str
):
    # AC-22: clearing a round needs no exam date
    before = HIGH if case == "wrong_review" else 0.96
    seed(room, before, "passed", step=1, on=TODAY)
    open_problem(room, "review" if case == "wrong_review" else "practice")
    prep_unavailable(room, monkeypatch, failure)
    room.script(**WRONG_ROUND, generate_problem=[generated()])

    events = room.say("(x-7)(x-7)")

    assert events[-1][0] == "done"
    assert row(room)["level"] != "passed"
    assert schedule(room) == (0, None)


def test_TM17_the_row_keeps_its_owner(room: Room):
    # with AC-7: the write still carries the token's tenant and user (topic-progress-db AC-1)
    seed(room, 0.9, "developing")
    exam_in(room, 30)
    open_problem(room, "probe")

    answer_right(room)

    assert (row(room)["tenant_id"], row(room)["user_id"]) == (USER.tenant_id, USER.user_id)
