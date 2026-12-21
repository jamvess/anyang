"""Spaced review of passed topics (TM-17 · specs/features/planner/spaced-review.md §2.1).

Pure functions over the `spacing:` section of config/learning.yaml (learning-model.md §3):
round k is `gap(k)` days after the day it is set, and no round is set once its gap is over
`max_gap_ratio_of_days_left` of the days left, or once it would fall on or after the exam.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta

from app.settings import SpacingConfig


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


def after_attempt(
    *,
    was: str,
    now: str,
    review: bool,
    is_correct: bool,
    current: ReviewSchedule,
    today: date,
    exam_date: date,
    cfg: SpacingConfig,
) -> tuple[str, ReviewSchedule]:
    """The level to write and the rounds after one counted attempt (spec §2.2). ``was`` is the
    stored level, ``now`` the level the formula gives after the attempt, ``review`` whether the
    problem was a review problem."""
    if review and was == "passed":
        if is_correct:
            return now, schedule(current.step + 1, today, exam_date, cfg)
        if cfg.reset_on_wrong:
            return "developing", NO_ROUND  # TM-17: a wrong review brings the level down
        return now, schedule(max(current.step, 1), today, exam_date, cfg)
    if was != "passed" and now == "passed":
        return now, schedule(1, today, exam_date, cfg)
    if was == "passed" and now != "passed":
        return now, NO_ROUND
    return now, current
