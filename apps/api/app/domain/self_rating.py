"""Mastery stars 1..max_stars, the learner's self-rating and the self-assessed readiness
(specs/features/planner/self-rating-stars.md §2.2-2.4 · learning-model.md v1.9 §1, §4, §5).

Code decides the stars, not the LLM (CLAUDE.md rule 1). Pure functions: every number comes
from ``cfg`` (config/learning.yaml → ``self_rating``); the caller reads ``topic_progress``.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.domain.bkt import Level
from app.settings import LearningConfig


@dataclass(frozen=True)
class SelfReadinessTopic:
    importance: int  # topics.importance 0-3; 0 = excluded (readiness.exclude_zero_star)
    signal_r: float
    self_rating: int | None  # the latest rating, pending or not; None = never rated


def is_pending(self_rated_at: datetime | None, last_seen_at: datetime | None) -> bool:
    """No counted attempt since the rating (§2.2): ``last_seen_at`` is written only by one."""
    if self_rated_at is None:
        return False
    return last_seen_at is None or self_rated_at > last_seen_at


def is_shown(
    self_rated_at: datetime | None,
    self_checked_at: datetime | None,
    last_seen_at: datetime | None,
) -> bool:
    """The card still shows the rating: it is pending, or its check was passed and no counted
    attempt came after the check (§2.2 ``shown`` · §10 item 2)."""
    if is_pending(self_rated_at, last_seen_at):
        return True
    if self_checked_at is None:
        return False
    return last_seen_at is None or self_checked_at >= last_seen_at


def mastery_stars(
    attempts: int,
    mastery_eff: float,
    level: Level | str,
    self_rating: int | None,
    shown: bool,
    cfg: LearningConfig,
) -> int:
    """§2.3: the shown rating, else ★ with no attempt, else the band of ``mastery_eff``;
    the top star from practice needs ``passed`` (§10 item 10)."""
    if shown and self_rating is not None:
        return self_rating
    if attempts == 0:
        return 1
    sr = cfg.self_rating
    star = 1 + sum(1 for edge in sr.star_band_edges if mastery_eff >= edge)
    if star == sr.max_stars and level != "passed":
        return sr.max_stars - 1
    return star


def start_mastery(
    mastery: float, self_rating: int | None, pending: bool, cfg: LearningConfig
) -> float:
    """Where BKT starts for the next counted attempt (§2.2): a pending rating replaces the
    row's value; the row keeps only what practice wrote."""
    if pending and self_rating is not None:
        return cfg.self_rating.mastery_by_star[self_rating]
    return mastery


def self_readiness(topics: Sequence[SelfReadinessTopic], cfg: LearningConfig) -> float | None:
    """§2.4: sum(r * mastery_by_star[rating]) / sum(r) with the filter of readiness; an unrated
    topic counts as ★; None when no topic was rated."""
    if not any(t.self_rating is not None for t in topics):
        return None
    counted = [t for t in topics if t.importance > 0 or not cfg.readiness.exclude_zero_star]
    total = sum(t.signal_r for t in counted)
    if total == 0:
        return 0.0
    by_star = cfg.self_rating.mastery_by_star
    return sum(t.signal_r * by_star[t.self_rating or 1] for t in counted) / total
