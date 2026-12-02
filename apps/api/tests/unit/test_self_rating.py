"""Self-rating, mastery stars 1-5 and self-assessed readiness
(specs/features/planner/self-rating-stars.md §2.2-2.4 · AC-1 to AC-11, AC-20 to AC-24).

No network, no database. Every threshold comes from config/learning.yaml through
get_settings(); tests that need another value change it with model_copy.

Interfaces these tests expect (to be built by /implement-feature):
- `app/domain/self_rating.py`:
  - `is_pending(self_rated_at, last_seen_at) -> bool` (§2.2)
  - `is_shown(self_rated_at, self_checked_at, last_seen_at) -> bool` (§2.2 `shown`)
  - `mastery_stars(attempts, mastery_eff, level, self_rating, shown, cfg) -> int` (§2.3)
  - `SelfReadinessTopic(importance, signal_r, self_rating)` and
    `self_readiness(topics, cfg) -> float | None` (§2.4)
- `LearningConfig.self_rating` with `max_stars`, `mastery_by_star` ({1..5: float}),
  `star_band_edges` (4 ascending floats)
- `ProgressFacts` gains `self_rating`, `self_rated_at`, `self_checked_at`, `last_seen_at`
  (all default None) and `room_problems.progress_state` starts BKT from
  `mastery_by_star[self_rating]` when the self-rating is pending (§2.2)
"""

import itertools
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.db.room_problems import ProgressFacts
from app.domain.bkt import ReadinessTopic, readiness, record_attempt, update_mastery
from app.domain.self_rating import (
    SelfReadinessTopic,
    is_pending,
    is_shown,
    mastery_stars,
    self_readiness,
)
from app.services.room_problems import progress_state
from app.settings import LearningConfig, get_settings

T = datetime(2026, 12, 1, 3, 0, tzinfo=UTC)
MS = timedelta(milliseconds=1)
EPS = 0.001


@pytest.fixture
def cfg() -> LearningConfig:
    return get_settings().learning


def bands(cfg: LearningConfig) -> list[tuple[float, float]]:
    """[low, high) of each star 1..max_stars from the config edges (the top band ends at 1)."""
    edges = [0.0, *cfg.self_rating.star_band_edges, 1.0]
    return list(itertools.pairwise(edges))


def middle(cfg: LearningConfig, star: int) -> float:
    low, high = bands(cfg)[star - 1]
    return (low + high) / 2


def top(cfg: LearningConfig) -> int:
    return cfg.self_rating.max_stars


# --- mastery stars from practice (§2.3 · TM-15) ---------------------------------------------


def test_TM15_mastery_stars_from_mastery_eff_bands(cfg: LearningConfig) -> None:
    # AC-1: the middle of every band gives its star; the top band needs `passed` (AC-cap).
    for star in range(1, top(cfg) + 1):
        level = "passed" if star == top(cfg) else "developing"
        assert mastery_stars(4, middle(cfg, star), level, None, False, cfg) == star


@pytest.mark.parametrize("mastery", [0.0, 0.5, 0.99])
def test_TM15_no_attempt_is_one_star(cfg: LearningConfig, mastery: float) -> None:
    # AC-1b: no counted attempt and nothing shown → ★ whatever the mastery value
    assert mastery_stars(0, mastery, "not_started", None, False, cfg) == 1


def test_TM15_mastery_stars_band_boundaries(cfg: LearningConfig) -> None:
    # AC-boundary-band: at every edge, e - ε is the lower star, e and e + ε the upper one.
    for upper, edge in enumerate(cfg.self_rating.star_band_edges, start=2):
        level = "passed"  # so the top edge is not capped (AC-cap is tested on its own)
        assert mastery_stars(3, edge - EPS, level, None, False, cfg) == upper - 1
        assert mastery_stars(3, edge, level, None, False, cfg) == upper
        assert mastery_stars(3, edge + EPS, level, None, False, cfg) == upper


@pytest.mark.parametrize(
    ("level", "expected"),
    [("developing", "capped"), ("weak", "capped"), ("passed", "top")],
)
def test_TM15_five_stars_need_passed(cfg: LearningConfig, level: str, expected: str) -> None:
    # AC-cap: the top band without `passed` shows one star less
    star = mastery_stars(5, middle(cfg, top(cfg)), level, None, False, cfg)
    assert star == (top(cfg) if expected == "top" else top(cfg) - 1)


def test_TM15_five_stars_cap_does_not_touch_a_shown_self_rating(cfg: LearningConfig) -> None:
    # AC-cap: a self-rating that is still shown is not capped
    assert mastery_stars(0, cfg.bkt.p_init, "weak", top(cfg), True, cfg) == top(cfg)


@pytest.mark.parametrize(
    ("self_rating", "shown", "mastery_star", "expected"),
    [
        pytest.param(5, True, 1, 5, id="AC-2 pending 5 over practice 1"),
        pytest.param(5, False, 3, 3, id="AC-3 not shown: practice wins"),
        pytest.param(1, True, 5, 1, id="AC-4 a lower self-rating is shown too"),
    ],
)
def test_PM08_shown_self_rating_overrides_mastery(
    cfg: LearningConfig, self_rating: int, shown: bool, mastery_star: int, expected: int
) -> None:
    eff = middle(cfg, mastery_star)
    assert mastery_stars(3, eff, "passed", self_rating, shown, cfg) == expected


def test_TM15_star_bands_from_config(cfg: LearningConfig) -> None:
    # AC-config: moving the edges moves the stars, no code change
    lowered = cfg.model_copy(
        update={
            "self_rating": cfg.self_rating.model_copy(
                update={"star_band_edges": [0.1, 0.2, 0.3, 0.4]}
            )
        }
    )
    assert mastery_stars(3, 0.35, "developing", None, False, lowered) == 4
    assert mastery_stars(3, 0.35, "developing", None, False, cfg) != 4


def test_PM08_self_rating_start_mastery_is_in_its_own_band(cfg: LearningConfig) -> None:
    # AC-consistent: rating s starts BKT inside the band of star s
    for star, (low, high) in enumerate(bands(cfg), start=1):
        start = cfg.self_rating.mastery_by_star[star]
        assert low <= start < high or (star == top(cfg) and start >= low)


# --- pending and shown (§2.2 · PM-08) --------------------------------------------------------


@pytest.mark.parametrize(
    ("rated_at", "pending"),
    [(T - MS, False), (T, False), (T + MS, True)],
    ids=["before last attempt", "same instant", "after last attempt"],
)
def test_PM08_pending_boundary(rated_at: datetime, pending: bool) -> None:
    # AC-boundary-pending: last_seen_at = T
    assert is_pending(rated_at, T) is pending


def test_PM08_pending_without_attempt_or_rating() -> None:
    # AC-5
    assert is_pending(T, None) is True
    assert is_pending(None, None) is False
    assert is_pending(None, T) is False


@pytest.mark.parametrize(
    ("checked_at", "shown"),
    [(T - MS, False), (T, True), (T + MS, True)],
    ids=["check before last attempt", "same instant", "check after last attempt"],
)
def test_PM08_checked_rating_stays_shown(checked_at: datetime, shown: bool) -> None:
    # AC-boundary-checked: rated before the last attempt (not pending), last_seen_at = T
    assert is_shown(T - timedelta(days=1), checked_at, T) is shown


def test_PM08_shown_covers_pending_and_checked(cfg: LearningConfig) -> None:
    # AC-2b: a passed check keeps the rating shown until a new counted attempt
    rated, checked = T - timedelta(hours=1), T
    assert is_shown(rated, checked, T) is True
    assert mastery_stars(4, middle(cfg, 3), "developing", 4, True, cfg) == 4
    later = T + timedelta(minutes=5)
    assert is_shown(rated, checked, later) is False
    assert mastery_stars(5, middle(cfg, 3), "developing", 4, False, cfg) == 3
    assert is_shown(T, None, None) is True  # pending alone
    assert is_shown(None, None, T) is False


# --- BKT starts from the self-rating (§2.2 · PM-02) -------------------------------------------


def row(**change) -> ProgressFacts:
    base = dict(
        topic_id=uuid.uuid4(),
        mastery=0.4,
        attempts_n=4,
        level="weak",
        d_max=1,
        correct_n=2,
        self_rating=None,
        self_rated_at=None,
        self_checked_at=None,
        last_seen_at=T,
    )
    return ProgressFacts(**(base | change))


def test_PM02_counted_attempt_starts_from_self_rating(cfg: LearningConfig) -> None:
    # AC-6, AC-7, AC-9: pending 5 → BKT starts at mastery_by_star[5], not the row's 0.4;
    # attempts and d_max still come from the row
    start = cfg.self_rating.mastery_by_star[5]
    state = progress_state(row(self_rating=5, self_rated_at=T + MS), cfg)
    assert state.mastery == pytest.approx(start)
    assert (state.attempts, state.d_max) == (4, 1)

    right = record_attempt(state, True, 2, True, cfg)
    wrong = record_attempt(state, False, 2, True, cfg)
    assert right.mastery == pytest.approx(update_mastery(start, True, cfg.bkt))
    assert wrong.mastery == pytest.approx(update_mastery(start, False, cfg.bkt))
    assert wrong.mastery < start  # a wrong answer lowers it
    assert wrong.d_max == 1  # the self-rating never moves d_max


def test_PM02_rating_that_is_not_pending_keeps_the_row_mastery(cfg: LearningConfig) -> None:
    # AC-6: once an attempt came after the rating, the row's value is the start again
    state = progress_state(row(self_rating=5, self_rated_at=T - MS), cfg)
    assert state.mastery == pytest.approx(0.4)


def test_PM02_uncounted_attempt_keeps_self_rating_pending(cfg: LearningConfig) -> None:
    # AC-8: an attempt that is not independent does not count, so nothing changes
    state = progress_state(row(self_rating=5, self_rated_at=T + MS), cfg)
    if cfg.bkt.count_only_independent:
        assert record_attempt(state, True, 3, False, cfg) is state
    assert is_pending(T + MS, T) is True


# --- readiness is not raised (PM-03) ------------------------------------------------------------


def test_PM03_self_rating_does_not_raise_readiness(cfg: LearningConfig) -> None:
    # AC-10, AC-11: readiness reads mastery_eff and attempts of the row, which a rating
    # never writes; a topic with no attempt counts 0 with or without a rating
    not_started = [ReadinessTopic(3, 1.0, 0.0, 0)]
    assert readiness(not_started, cfg) == 0.0
    practised = row(self_rating=5, self_rated_at=T + MS, mastery=0.6)
    assert practised.mastery == 0.6  # the rating sits beside the mastery, not in it
    assert readiness([ReadinessTopic(3, 1.0, practised.mastery, 4)], cfg) == pytest.approx(0.6)


# --- self-assessed readiness (§2.4 · PM-08) ---------------------------------------------------


@pytest.mark.parametrize(
    ("ratings", "weights"),
    [
        pytest.param((5, 1), (0.5, 0.5), id="AC-20 equal weights"),
        pytest.param((4, None), (0.75, 0.25), id="AC-21 unrated counts as one star"),
    ],
)
def test_PM08_self_readiness_weighted_by_signal_r(
    cfg: LearningConfig, ratings: tuple, weights: tuple
) -> None:
    by_star = cfg.self_rating.mastery_by_star
    topics = [SelfReadinessTopic(3, r, s) for s, r in zip(ratings, weights, strict=True)]
    expected = sum(r * by_star[s or 1] for s, r in zip(ratings, weights, strict=True))
    assert self_readiness(topics, cfg) == pytest.approx(expected / sum(weights))


def test_PM08_self_readiness_null_and_zero_weight(cfg: LearningConfig) -> None:
    # AC-22: no rating at all → None · ratings but Σr = 0 → 0.0
    assert self_readiness([SelfReadinessTopic(3, 0.5, None)] * 2, cfg) is None
    assert self_readiness([], cfg) is None
    assert self_readiness([SelfReadinessTopic(3, 0.0, 5)], cfg) == 0.0
    # AC-23: an excluded topic (importance 0) counts in neither sum
    by_star = cfg.self_rating.mastery_by_star
    topics = [SelfReadinessTopic(0, 0.5, 5), SelfReadinessTopic(2, 0.5, 2)]
    if cfg.readiness.exclude_zero_star:
        assert self_readiness(topics, cfg) == pytest.approx(by_star[2])


def test_PM08_self_readiness_keeps_rating_after_practice(cfg: LearningConfig) -> None:
    # AC-24: the inputs carry the rating, not the practice: a weak result does not change it
    by_star = cfg.self_rating.mastery_by_star
    assert self_readiness([SelfReadinessTopic(3, 1.0, 5)], cfg) == pytest.approx(by_star[5])
    assert readiness([ReadinessTopic(3, 1.0, 0.2, 3)], cfg) == pytest.approx(0.2)
