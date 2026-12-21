"""The spaced review formula (specs/features/planner/spaced-review.md §2.1 · AC-1 to AC-6)
and the cap of a wrong review (AC-10, domain part).

Pure functions, no I/O. Every threshold comes from config/learning.yaml `spacing:`; the day
counts of AC-2 are the examples of learning-model.md §3 (spec §3).

Interfaces these tests expect (to be built by /implement-feature):
- `app.domain.spacing.gap(k, cfg) -> int`: `floor(first_gap_days * growth_factor^(k-1) + 0.5)`
- `app.domain.spacing.next_round(k, today, exam_date, cfg) -> date | None`
- `app.domain.spacing.ReviewSchedule(step, next_review_at)` (a frozen dataclass)
"""

import math
from datetime import date, timedelta

import pytest

from app.domain.spacing import ReviewSchedule, gap, next_round, reset_mastery
from app.settings import get_settings

CFG = get_settings().learning.spacing
START = date(2027, 1, 1)  # the day the topic passes


def round_half_up(x: float) -> int:
    return math.floor(x + 0.5)


def days_where_limit_is(value: float) -> int:
    """The days left at which `max_gap_ratio_of_days_left * days_left` equals ``value``."""
    days = value / CFG.max_gap_ratio_of_days_left
    assert days == int(days), "pick a config where the boundary falls on a whole day"
    return int(days)


def rounds(days_left_at_pass: int) -> list[int]:
    """Days after passing of every scheduled round, answering each one right on its day."""
    exam = START + timedelta(days=days_left_at_pass)
    today, k, found = START, 1, []
    while (when := next_round(k, today, exam, CFG)) is not None:
        found.append((when - START).days)
        today, k = when, k + 1
    return found


# --- AC-1 · AC-6 · gap ---------------------------------------------------------------------------


def test_TM17_gap_grows_1_3_6_16_rounding_half_up():
    # AC-1: k = 2 is 2.5, which rounds up to 3 (Python's round() would give 2)
    assert [gap(k, CFG) for k in (1, 2, 3, 4)] == [
        round_half_up(CFG.first_gap_days * CFG.growth_factor ** (k - 1)) for k in (1, 2, 3, 4)
    ]
    assert [gap(k, CFG) for k in (1, 2, 3, 4)] == [1, 3, 6, 16]  # the example of learning-model §3


def test_TM17_gap_reads_only_the_config():
    # AC-6: another config, other gaps (no number in the code)
    other = CFG.model_copy(update={"first_gap_days": 2, "growth_factor": 2})

    assert [gap(k, other) for k in (1, 2, 3)] == [2, 4, 8]


# --- AC-2 · the examples of learning-model.md §3 -------------------------------------------------


@pytest.mark.parametrize(
    ("days_left_at_pass", "scheduled"),
    [(7, [1]), (12, [1]), (30, [1, 4]), (60, [1, 4, 10])],
)
def test_TM17_rounds_follow_the_examples_of_learning_model(days_left_at_pass, scheduled):
    # AC-2: days_left is counted on the day each round is set, not on the day the topic passed
    assert rounds(days_left_at_pass) == scheduled


# --- AC-3 · AC-4 · AC-5 · boundaries -------------------------------------------------------------


@pytest.mark.parametrize(
    ("offset", "scheduled"),
    [(-1, False), (0, True), (1, True)],  # limit = gap - ε, = gap, gap + ε
)
def test_TM17_a_round_is_set_up_to_the_ratio_of_days_left(offset, scheduled):
    # AC-3: k = 2 stops once gap(2) > max_gap_ratio_of_days_left * days_left
    days = days_where_limit_is(gap(2, CFG)) + offset
    today = START
    exam = today + timedelta(days=days)

    when = next_round(2, today, exam, CFG)

    assert (when is not None) is scheduled
    if scheduled:
        assert when == today + timedelta(days=gap(2, CFG))


@pytest.mark.parametrize("offset", [0, -1])  # ratio * days_left = min_gap_days, and below it
def test_TM17_the_first_round_keeps_min_gap_days_when_the_ratio_is_smaller(offset):
    # AC-4: the limit never falls under min_gap_days, so the first round is still set
    days = days_where_limit_is(CFG.min_gap_days) + offset
    exam = START + timedelta(days=days)

    assert next_round(1, START, exam, CFG) == START + timedelta(days=gap(1, CFG))


def test_TM17_the_first_round_two_days_before_the_exam_is_the_day_before_it():
    # AC-4: days_left = 2 → the round is on exam - 1
    exam = START + timedelta(days=2)

    assert next_round(1, START, exam, CFG) == exam - timedelta(days=1)


@pytest.mark.parametrize("days_left", [1, 0, -1])
def test_TM17_no_round_on_or_after_the_exam_day(days_left):
    # AC-5: today + gap ≥ exam_date is cut (spec §10 item 3), and so is an exam already over
    exam = START + timedelta(days=days_left)

    assert next_round(1, START, exam, CFG) is None


def test_TM17_review_schedule_has_a_step_and_a_date():
    # spec §2.1 item 4: no round is (0, None)
    assert ReviewSchedule(0, None) == ReviewSchedule(step=0, next_review_at=None)
    assert ReviewSchedule(1, START).next_review_at == START


@pytest.mark.parametrize("mastery", [0.99, 0.3])
def test_TM17_a_wrong_review_caps_mastery_at_the_unproven_cap(mastery: float):
    # AC-10 (domain): halfway between weak and mastered; a lower mastery is left as it is
    learning = get_settings().learning
    cap = (learning.bkt.weak_below + learning.bkt.mastery_threshold) / 2
    assert reset_mastery(mastery, learning) == pytest.approx(min(mastery, cap))
