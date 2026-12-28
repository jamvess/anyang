"""When the tutor offers to end the session: the time studied today and the reason
(specs/features/tutor/session-end-offer.md §2.2-2.5 · AC-1 to AC-7, AC-21 · TM-12).

Pure functions, no network. The idle gap comes from config/learning.yaml and the texts from
config/messages.yaml (`room.end_offer_*`).

Interfaces these tests expect (to be built by /implement-feature):
- `app.domain.end_offer.studied_minutes(times, now, idle_minutes) -> float`: ``times`` are the
  aware times of the session's start and messages; only today's in Bangkok count
- `app.domain.end_offer.end_offer(*, passed, total, studied, limit, topic_passed_now, offered)
  -> "ready" | "time" | "goal" | None`: ``offered`` holds the reasons already offered today
- `RoomTextsConfig.end_offer_ready`, `end_offer_time`, `end_offer_goal`
"""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.domain.end_offer import end_offer, studied_minutes
from app.settings import RoomTextsConfig, get_settings

CFG = get_settings().learning
IDLE = CFG.session.idle_minutes_to_end
LIMIT = CFG.planner.default_session_minutes
TEXTS = get_settings().messages.room
KEYS = ("end_offer_ready", "end_offer_time", "end_offer_goal")
BUTTON = "จบการติว"  # the button of the room header (session-end-ui.md)
EPS = 0.01
NOON = datetime(2026, 11, 11, 5, 0, tzinfo=UTC)  # 12:00 in Bangkok


def reason(**change):
    """Nothing to offer, unless ``change`` says so."""
    facts = {
        "passed": 0,
        "total": 6,
        "studied": 0.0,
        "limit": LIMIT,
        "topic_passed_now": False,
        "offered": frozenset(),
    }
    return end_offer(**{**facts, **change})


def before(*minutes: float) -> list[datetime]:
    return [NOON - timedelta(minutes=m) for m in minutes]


# --- the reason (§2.2) --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("studied", "expected"), [(LIMIT - EPS, None), (LIMIT, "time"), (LIMIT + EPS, "time")]
)
def test_TM12_time_is_up_at_the_minutes_of_the_day(studied: float, expected):
    # AC-1
    assert reason(studied=studied) == expected


@pytest.mark.parametrize(
    ("passed", "total", "expected"), [(5, 6, None), (6, 6, "ready"), (0, 0, None)]
)
def test_TM12_ready_when_every_topic_is_passed(passed: int, total: int, expected):
    # AC-2
    assert reason(passed=passed, total=total) == expected


@pytest.mark.parametrize(("now_passed", "expected"), [(True, "goal"), (False, None)])
def test_TM12_the_goal_is_a_topic_passed_by_this_answer(now_passed: bool, expected):
    # AC-3
    assert reason(passed=1, topic_passed_now=now_passed) == expected


def test_TM12_only_the_strongest_reason_is_offered():
    # AC-4
    assert reason(passed=6, studied=LIMIT, topic_passed_now=True) == "ready"
    assert reason(passed=1, studied=LIMIT, topic_passed_now=True) == "time"


@pytest.mark.parametrize(
    ("offered", "goal", "time", "ready"),
    [
        ({"goal"}, None, "time", "ready"),
        ({"time"}, None, None, "ready"),
        ({"goal", "time"}, None, None, "ready"),
        ({"ready"}, None, None, None),
    ],
    ids=["goal", "time", "goal and time", "ready"],
)
def test_TM12_an_offer_comes_again_only_for_a_stronger_reason(offered, goal, time, ready):
    # AC-5
    done = frozenset(offered)
    assert reason(topic_passed_now=True, offered=done) == goal
    assert reason(studied=LIMIT, offered=done) == time
    assert reason(studied=LIMIT, topic_passed_now=True, offered=done) == time
    assert reason(passed=6, studied=LIMIT, topic_passed_now=True, offered=done) == ready


# --- the time studied today (§2.3) --------------------------------------------------------------


@pytest.mark.parametrize(("gap", "counts"), [(IDLE - EPS, True), (IDLE, True), (IDLE + EPS, False)])
def test_TM12_a_gap_longer_than_idle_is_not_studied(gap: float, counts: bool):
    # AC-6: 5 minutes, the gap, then 2 minutes up to now
    times = before(2 + gap + 5, 2 + gap, 2)
    expected = 7 + (gap if counts else 0)
    assert studied_minutes(times, NOON, IDLE) == pytest.approx(expected)


def test_TM12_the_time_of_the_session_does_not_need_an_order():
    times = before(3, 9, 6)
    assert studied_minutes(times, NOON, IDLE) == pytest.approx(9)
    assert studied_minutes([], NOON, IDLE) == 0


def test_TM12_a_session_left_open_starts_again_the_next_day():
    # AC-7: 40 minutes yesterday, then 5 minutes today
    yesterday = [t - timedelta(days=1) for t in before(40, 30, 20, 10, 0)]
    assert studied_minutes([*yesterday, *before(5, 3)], NOON, IDLE) == pytest.approx(5)


def test_TM12_the_day_changes_at_midnight_in_bangkok():
    # AC-7: 23:59 and 00:01 are two days there, one day in UTC
    midnight = datetime(2026, 11, 10, 17, 0, tzinfo=UTC)
    late, early = midnight - timedelta(minutes=1), midnight + timedelta(minutes=1)
    now = midnight + timedelta(minutes=4)
    assert studied_minutes([late, early], now, IDLE) == pytest.approx(3)


# --- the texts (§2.5) ---------------------------------------------------------------------------


def test_TM12_the_texts_name_the_button_and_no_gendered_ending():
    # AC-21
    texts = [getattr(TEXTS, key) for key in KEYS]
    assert len(set(texts)) == len(texts)
    for text in texts:
        assert BUTTON in text
        assert not any(ending in text for ending in ("ครับ", "ค่ะ", "คะ"))


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize(
    "bad",
    ["", "พอแค่นี้ก็ได้นะ", f'กด "{BUTTON}" ได้เลยครับ', f'กด "{BUTTON}" ได้เลยค่ะ', f"{BUTTON} {{topic}}"],
    ids=["empty", "no button", "male", "female", "placeholder"],
)
def test_TM12_a_wrong_text_stops_the_api_from_starting(key: str, bad: str):
    # AC-21
    with pytest.raises(ValidationError):
        RoomTextsConfig.model_validate({**TEXTS.model_dump(), key: bad})


def test_TM12_two_reasons_never_share_a_text():
    # AC-21: a saved offer is known by its text (§2.4 item 2)
    same = {**TEXTS.model_dump(), "end_offer_goal": TEXTS.model_dump().get("end_offer_time")}
    with pytest.raises(ValidationError, match="end_offer"):
        RoomTextsConfig.model_validate(same)
