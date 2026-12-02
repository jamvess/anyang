"""Config of self-rating stars (specs/features/planner/self-rating-stars.md · AC-config, §5,
§10 items 6 and 11).

Interfaces these tests expect: `SelfRatingConfig` in app/settings.py (`max_stars`,
`mastery_by_star`, `star_band_edges`) with the validators of spec §11, and
`PlannerConfig.self_rating_check_from_stars`, `self_rating_check_problems`.
"""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.settings import SelfRatingConfig, get_settings

MIGRATION = (
    Path(__file__).resolve().parents[4]
    / "supabase"
    / "migrations"
    / "0012_topic_progress_self_rating.sql"
)


def valid() -> dict:
    return get_settings().learning.self_rating.model_dump()


def test_PM08_self_rating_config_loads() -> None:
    cfg = get_settings().learning
    sr = cfg.self_rating
    assert set(sr.mastery_by_star) == set(range(1, sr.max_stars + 1))
    assert len(sr.star_band_edges) == sr.max_stars - 1
    # §10 item 6: the ends of the scale are p_init and the mastery threshold
    assert sr.mastery_by_star[1] == pytest.approx(cfg.bkt.p_init)
    assert sr.mastery_by_star[sr.max_stars] == pytest.approx(cfg.bkt.mastery_threshold)
    assert 1 <= cfg.planner.self_rating_check_from_stars <= sr.max_stars
    assert cfg.planner.self_rating_check_problems >= 1


FOUR = {1: 0.3, 2: 0.5, 3: 0.7, 4: 0.9}


@pytest.mark.parametrize(
    ("change", "field"),
    [
        pytest.param({"star_band_edges": [0.5, 0.4, 0.7, 0.9]}, "star_band_edges", id="unsorted"),
        pytest.param({"star_band_edges": [0.4, 0.5, 0.7]}, "star_band_edges", id="edge short"),
        pytest.param({"mastery_by_star": FOUR}, "mastery_by_star", id="a star missing"),
        pytest.param({"mastery_by_star": FOUR | {5: 1.2}}, "mastery_by_star", id="above 1"),
    ],
)
def test_PM08_self_rating_config_invalid_fails_at_load(change: dict, field: str) -> None:
    # AC-config: a broken self_rating section fails when config loads, not in a request
    with pytest.raises(ValidationError, match=field):
        SelfRatingConfig.model_validate(valid() | change)


def test_PM08_max_stars_matches_the_sql_check() -> None:
    # §10 item 11: the 1-5 range is a SQL check (like planner_decisions.mode in 0011);
    # changing max_stars needs a new migration, and this test says so
    sql = MIGRATION.read_text(encoding="utf-8")
    check = re.search(r"self_rating\s+between\s+(\d+)\s+and\s+(\d+)", sql)
    assert check, "check on topic_progress.self_rating not found in 0012"
    assert (int(check.group(1)), int(check.group(2))) == (
        1,
        get_settings().learning.self_rating.max_stars,
    )
