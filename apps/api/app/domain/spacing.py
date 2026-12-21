"""Spaced review of passed topics (TM-17 · specs/features/planner/spaced-review.md §2.1).

Pure functions over the `spacing:` section of config/learning.yaml (learning-model.md §3):
round k is `gap(k)` days after the day it is set, and no round is set once its gap is over
`max_gap_ratio_of_days_left` of the days left, or once it would fall on or after the exam.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.bkt import unproven_cap
from app.settings import LearningConfig, SpacingConfig


@dataclass(frozen=True)
class ReviewSchedule:
    """`topic_progress.review_step` and `next_review_at`: the round k that is booked and its day;
    no round is (0, None) (spec §2.1 item 4)."""

    step: int
    next_review_at: date | None


NO_ROUND = ReviewSchedule(0, None)


def round_half_up(x: float) -> int:
    """`floor(x + 0.5)`: Python's round() takes 2.5 to 2 (learning-model.md §3)."""
    return math.floor(x + 0.5)


def gap(k: int, cfg: SpacingConfig) -> int:
    """Days from the day round k is set to the round (k >= 1)."""
    return round_half_up(cfg.first_gap_days * cfg.growth_factor ** (k - 1))


def next_round(k: int, today: date, exam_date: date, cfg: SpacingConfig) -> date | None:
    """The day of round k set on ``today``, or None: its gap is over the limit of the days left
    counted today (the topic is reviewed again in Final mode), or the day is not before the
    exam (spec §2.1 item 3 · §10 item 3)."""
    days_left = (exam_date - today).days
    limit = max(cfg.min_gap_days, cfg.max_gap_ratio_of_days_left * days_left)
    days = gap(k, cfg)
    if days > limit:
        return None
    when = today + timedelta(days=days)
    return when if when < exam_date else None


def schedule(k: int, today: date, exam_date: date, cfg: SpacingConfig) -> ReviewSchedule:
    """Round k as the two stored values."""
    when = next_round(k, today, exam_date, cfg)
    return ReviewSchedule(k, when) if when is not None else NO_ROUND


def failed_review(*, was: str, review: bool, is_correct: bool, cfg: SpacingConfig) -> bool:
    """A wrong answer (giving up included) to a review problem of a passed topic, with
    `reset_on_wrong` on: its mastery is capped by `reset_mastery` (spec §2.2 item 2)."""
    return review and was == "passed" and not is_correct and cfg.reset_on_wrong


def reset_mastery(mastery: float, cfg: LearningConfig) -> float:
    """TM-17 "a wrong review brings the level down": mastery no higher than the cap of a topic
    not yet proven at its target (`bkt.unproven_cap`), so every reader of mastery computes the
    lower level, and passing again takes new right answers (spec §10 item 1)."""
    return min(mastery, unproven_cap(cfg))


def after_attempt(
    *,
    was: str,
    now: str,
    review: bool,
    is_correct: bool,
    current: ReviewSchedule,
    today: date,
    exam_date: date | None,
    cfg: SpacingConfig,
) -> ReviewSchedule:
    """The rounds after one counted attempt (spec §2.2). ``was`` is the stored level, ``now``
    the level after the attempt (a failed review already capped), ``review`` whether the
    problem was a review problem. Only passed topics have rounds. Without ``exam_date`` no new
    round is booked and the stored one stays (§2.3 item 3)."""

    def book(k: int) -> ReviewSchedule:
        return current if exam_date is None else schedule(k, today, exam_date, cfg)

    if now != "passed":
        return NO_ROUND if was == "passed" else current
    if review and was == "passed":
        if is_correct:
            return book(current.step + 1)
        return book(max(current.step, 1))  # reset_on_wrong off and still passed: round k again
    if was != "passed":
        return book(1)
    return current
