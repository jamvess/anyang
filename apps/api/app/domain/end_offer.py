"""When the tutor offers to end the session, and why
(specs/features/tutor/session-end-offer.md §2.2-2.4 · TM-12).

Pure functions: the caller reads the facts and gives the minutes of the day and the idle gap
(config/learning.yaml or the prep's `daily_minutes`). An offer never ends the session."""

from collections.abc import Collection, Iterable
from datetime import datetime
from itertools import pairwise
from typing import Literal

from app.domain.exam_prep import bangkok_today

EndReason = Literal["goal", "time", "ready"]

# From the weakest to the strongest (§2.4 item 1).
_STRENGTH: tuple[EndReason, ...] = ("goal", "time", "ready")


def studied_minutes(times: Iterable[datetime], now: datetime, idle_minutes: float) -> float:
    """§2.3: the minutes studied today (Bangkok) up to ``now``, from the times of the session's
    start and messages; a gap longer than ``idle_minutes`` was spent away and counts as 0."""
    today = bangkok_today(now)
    points = sorted([*(t for t in times if bangkok_today(t) == today), now])
    gaps = ((later - earlier).total_seconds() / 60 for earlier, later in pairwise(points))
    return sum(gap for gap in gaps if gap <= idle_minutes)


def end_offer(
    *,
    passed: int,
    total: int,
    studied: float,
    limit: float,
    topic_passed_now: bool,
    offered: Collection[EndReason],
) -> EndReason | None:
    """§2.2, §2.4: the strongest reason that holds, if it is stronger than every reason in
    ``offered`` (today's offers of this session). ``passed`` of ``total`` topics that count."""
    holds: dict[EndReason, bool] = {
        "ready": 0 < total <= passed,
        "time": studied >= limit,
        "goal": topic_passed_now,
    }
    strongest = max((r for r in _STRENGTH if holds[r]), key=_STRENGTH.index, default=None)
    if strongest is None:
        return None
    before = max((_STRENGTH.index(r) for r in offered), default=-1)
    return strongest if _STRENGTH.index(strongest) > before else None
