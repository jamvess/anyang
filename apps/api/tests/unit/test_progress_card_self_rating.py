"""The progress card with mastery stars, importance and self-assessed readiness, the demo card,
and the open_session v3 facts (specs/features/planner/self-rating-stars.md §2.5, §7 · AC-18,
AC-19, AC-demo, AC-6 in the room).

No network. The room uses the fakes of topic-progress-db.md (#135) with the new columns of
`topic_progress`; every expected number comes from config/learning.yaml.

Interfaces these tests expect (to be built by /implement-feature):
- `ProgressTopic` fields: id, name, mastery_stars (1..max_stars), importance (0-3), level,
  review_due, origin · no `stars`
- `ProgressCardEvent.self_readiness: float | None`
- `ProgressFacts` gains self_rating, self_rated_at, self_checked_at, last_seen_at
- `room_opening.topic_lines` and `domain.room.focus_text` write importance, not "ดาว"
- prompts/open_session/v3.md and config/ai.yaml open_session.prompt = v3
"""

import asyncio
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.db.room_problems import ProgressFacts, get_problem_repository
from app.domain.bkt import update_mastery
from app.domain.room import focus_text
from app.main import app
from app.models.room import ProgressCardEvent, ProgressTopic
from app.services.demo_room import DemoRoomState
from app.services.dev_uploads import get_local_mode
from app.services.room_opening import topic_lines
from app.settings import get_settings
from tests.unit import test_room_sessions_api as room_api
from tests.unit.test_room_answers_db import RIGHT_ROUND, factor_problem
from tests.unit.test_room_problems_api import LIMIT, OPEN, event, generated, script
from tests.unit.test_topic_progress_db import ProgressProblemRepo
from tests.unit.test_tutor_reply_stream_api import parse_sse

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in

SETTINGS = get_settings()
CFG = SETTINGS.learning
PROMPTS = SETTINGS.env.prompts_dir
FIELDS = {"id", "name", "mastery_stars", "importance", "level", "review_due", "origin"}
LONG_AGO = datetime(2026, 1, 1, tzinfo=UTC)


def card_topic(**change: Any) -> dict[str, Any]:
    return {
        "id": "t1",
        "name": "ลิมิต",
        "mastery_stars": 1,
        "importance": 3,
        "level": "not_started",
        "review_due": False,
        "origin": "doc",
    } | change


# --- the schema (AC-18) -------------------------------------------------------------------------


def test_TM15_progress_card_has_mastery_stars_and_importance() -> None:
    assert set(ProgressTopic.model_fields) == FIELDS
    assert "self_readiness" in ProgressCardEvent.model_fields
    ProgressTopic.model_validate(card_topic(mastery_stars=CFG.self_rating.max_stars))
    for bad in (0, CFG.self_rating.max_stars + 1):
        with pytest.raises(ValidationError):
            ProgressTopic.model_validate(card_topic(mastery_stars=bad))
    with pytest.raises(ValidationError):  # the old field fails loudly (decision 4)
        ProgressTopic.model_validate(card_topic() | {"stars": 2})
    card = {"days_left": 3, "passed": 0, "total": 1, "readiness": 0.0, "topics": [card_topic()]}
    assert ProgressCardEvent.model_validate(card | {"self_readiness": None}).self_readiness is None


def test_TM15_openapi_card_has_no_stars() -> None:
    with TestClient(app) as c:
        schemas = c.get("/openapi.json").json()["components"]["schemas"]
    assert set(schemas["ProgressTopic"]["properties"]) == FIELDS
    assert "self_readiness" in schemas["ProgressCardEvent"]["properties"]


# --- the room's card (AC-18, AC-19, AC-6) ---------------------------------------------------------


@dataclass
class RatedProblemRepo(ProgressProblemRepo):
    """#135's fake, keeping the self-rating columns of a row."""

    @staticmethod
    def _facts(row: dict[str, Any]) -> ProgressFacts:
        return ProgressFacts(
            topic_id=row["topic_id"],
            mastery=row["mastery"],
            attempts_n=row["attempts_n"],
            level=row["level"],
            d_max=row["d_max"],
            correct_n=row["correct_n"],
            self_rating=row.get("self_rating"),
            self_rated_at=row.get("self_rated_at"),
            self_checked_at=row.get("self_checked_at"),
            last_seen_at=row.get("last_seen_at"),
        )


@pytest.fixture
def problems(signed_in, repo) -> RatedProblemRepo:
    app.dependency_overrides[get_local_mode] = lambda: False
    rated = RatedProblemRepo()
    app.dependency_overrides[get_problem_repository] = lambda: rated
    return rated


def rated_row(rating: int, **change: Any) -> dict[str, Any]:
    return {
        "topic_id": LIMIT.id,
        "mastery": CFG.bkt.p_init,
        "attempts_n": 0,
        "correct_n": 0,
        "d_max": 0,
        "level": "not_started",
        "self_rating": rating,
        "self_rated_at": datetime.now(UTC),
        "self_checked_at": None,
        "last_seen_at": None,
    } | change


def open_card(signed_in: TestClient, fake) -> dict[str, Any]:
    script(fake, open_session=["สวัสดี"])
    return event(parse_sse(signed_in.post(OPEN).text), "progress_card")


def test_TM15_room_card_shows_rating_importance_and_self_readiness(
    signed_in: TestClient, fake, problems: RatedProblemRepo
) -> None:
    # AC-18, AC-19, AC-2 in the room: the pending rating is the star; importance is the
    # topic's own; self_readiness weighs the rating (unrated topics count as ★, §2.4)
    problems.rows[LIMIT.id] = rated_row(4)

    card = open_card(signed_in, fake)

    limit = next(t for t in card["topics"] if t["id"] == str(LIMIT.id))
    assert set(limit) == FIELDS
    assert (limit["mastery_stars"], limit["importance"]) == (4, LIMIT.importance)
    by_star = CFG.self_rating.mastery_by_star
    weights = {t.id: t.signal_r for t in problems.topics}
    expected = sum(
        r * (by_star[4] if tid == LIMIT.id else by_star[1]) for tid, r in weights.items()
    ) / sum(weights.values())
    assert card["self_readiness"] == pytest.approx(expected)
    assert card["readiness"] == 0.0  # no attempt anywhere (decision 2)


def test_TM15_room_card_without_ratings_has_null_self_readiness(
    signed_in: TestClient, fake, problems: RatedProblemRepo
) -> None:
    card = open_card(signed_in, fake)
    assert card["self_readiness"] is None
    assert all(t["mastery_stars"] == 1 for t in card["topics"])  # AC-1b


def test_PM02_room_attempt_starts_from_the_pending_rating(
    signed_in: TestClient, repo, fake, problems: RatedProblemRepo
) -> None:
    # AC-6 in the room: the row's mastery is p_init, the rating 5 is the start of BKT
    problems.rows[LIMIT.id] = rated_row(5, self_rated_at=LONG_AGO + timedelta(days=1))
    session = repo.add_session()
    problems.problems.append(factor_problem(session.id))  # LIMIT
    script(fake, **RIGHT_ROUND, generate_problem=[generated()])

    room_api.send(signed_in, session.id, "x^2-49 = (x-7)(x+7)")

    row = problems.rows[LIMIT.id]
    start = CFG.self_rating.mastery_by_star[5]
    assert row["mastery"] == pytest.approx(update_mastery(start, True, CFG.bkt))
    assert row["last_seen_at"] is not None


# --- the demo card (AC-demo) ----------------------------------------------------------------------


def test_TM15_demo_card_uses_new_fields() -> None:
    card = asyncio.run(DemoRoomState().progress_card("demo-key"))
    assert card is not None
    assert card.self_readiness is None
    for t in card.topics:
        assert set(t.model_dump()) == FIELDS
        assert t.mastery_stars == 1  # nothing answered yet


# --- open_session v3 (§7) ------------------------------------------------------------------------


def test_TM15_open_session_facts_name_importance() -> None:
    card = ProgressCardEvent(
        days_left=5,
        passed=0,
        total=1,
        readiness=0.0,
        self_readiness=None,
        topics=[ProgressTopic.model_validate(card_topic(mastery_stars=4, importance=2))],
    )
    line = topic_lines(card)
    assert "ดาว" not in line
    assert "ความสำคัญ 2/3" in line
    focus = focus_text(replace(LIMIT, importance=3), "weak")
    assert "ดาว" not in focus
    assert "ความสำคัญ 3/3" in focus


def test_TM15_open_session_prompt_is_v3() -> None:
    assert SETTINGS.ai.purposes["open_session"].prompt == "v3"
    v3 = (PROMPTS / "open_session" / "v3.md").read_text(encoding="utf-8")
    assert "stars" not in v3
    assert "importance" in v3
    assert (PROMPTS / "open_session" / "v2.md").exists()  # the old version stays


def test_TM15_session_summary_prompt_is_unchanged() -> None:
    # §10 item 5: session_summary never read the stars
    assert SETTINGS.ai.purposes["session_summary"].prompt == "v1"
