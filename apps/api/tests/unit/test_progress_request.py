"""Asking for progress in the middle of a session: the request and the short summary
(specs/features/tutor/progress-mid-session.md §2.1, §2.3 · AC-1 to AC-6 · TM-11, TM-02, PM-03).

Pure functions, no network. The phrases and the templates come from config/messages.yaml
(`room.*`); the expected texts are the config templates filled in, never copied here.

Interfaces these tests expect (to be built by /implement-feature):
- `app.domain.progress_request.asks_progress(text, phrases) -> bool`
- `app.domain.progress_request.readiness_percent(readiness) -> int`
- `app.domain.progress_request.progress_summary(*, days_left, passed, total, readiness, pending,
  texts) -> str`
- `RoomTextsConfig.progress_phrases`, `progress_summary`, `progress_summary_exam_day`,
  `progress_back_to_problem`, `progress_unavailable`
"""

import pytest

from app.domain.progress_request import asks_progress, progress_summary, readiness_percent
from app.settings import get_settings

TEXTS = get_settings().messages.room
PHRASES = TEXTS.progress_phrases


# --- the request (§2.1) -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "ขอดูความคืบหน้า",
        "ขอดู ความ คืบหน้า หน่อย",
        "ความก้าวหน้าเป็นไงบ้าง",
        "PROGRESS",
        "ขอดู progress",
        "ความ\u200bคืบหน้า",
    ],
)
def test_TM11_a_message_with_a_phrase_asks_for_progress(text: str):
    # AC-1
    assert asks_progress(text, PHRASES) is True


@pytest.mark.parametrize("text", ["", "x^2+2x+1", "ไม่เข้าใจข้อนี้", "ขอดูเฉลย", "คืบ"])
def test_TM11_other_messages_do_not_ask_for_progress(text: str):
    # AC-1
    assert asks_progress(text, PHRASES) is False


def test_TM11_the_phrases_come_from_the_config():
    # AC-2: the default phrases are in the config, and other phrases replace them
    assert "ความคืบหน้า" in PHRASES
    assert asks_progress("ขอดูคะแนน", ["ดูคะแนน"]) is True
    assert asks_progress("ขอดูความคืบหน้า", ["ดูคะแนน"]) is False


# --- the summary (§2.3) -------------------------------------------------------------------------


def summary(days_left: int, pending: bool = False, readiness: float = 0.46) -> str:
    return progress_summary(
        days_left=days_left, passed=2, total=6, readiness=readiness, pending=pending, texts=TEXTS
    )


@pytest.mark.parametrize(
    ("days_left", "key"),
    [(1, "progress_summary"), (0, "progress_summary_exam_day"), (-1, "progress_summary_exam_day")],
)
def test_TM11_TM02_the_summary_follows_the_days_left(days_left: int, key: str):
    # AC-3 · boundary of days_left at 0
    template = getattr(TEXTS, key)
    expected = template.format(passed=2, total=6, readiness=46, days=days_left)
    assert summary(days_left) == expected
    assert "46%" in expected


@pytest.mark.parametrize(
    ("readiness", "percent"), [(0.455, 46), (0.4549, 45), (0.0, 0), (1.0, 100)]
)
def test_PM03_readiness_is_rounded_like_the_card(readiness: float, percent: int):
    # AC-4 · Math.round of ProgressCard.tsx: half up
    assert readiness_percent(readiness) == percent


@pytest.mark.parametrize("days_left", [5, 0])
def test_TM11_a_pending_problem_adds_the_way_back(days_left: int):
    # AC-5
    with_problem = summary(days_left, pending=True)
    without = summary(days_left, pending=False)
    assert with_problem == f"{without} {TEXTS.progress_back_to_problem}"
    assert not without.endswith(TEXTS.progress_back_to_problem)


def test_TM02_the_summary_names_no_topic():
    # AC-6: the summary is built from numbers only, so no topic name and no plan
    names = ["ลิมิต", "แยกตัวประกอบ", "กราฟ"]
    for days_left in (5, 0):
        for pending in (False, True):
            text = summary(days_left, pending)
            assert not any(name in text for name in names)
    for key in ("progress_summary", "progress_summary_exam_day", "progress_back_to_problem"):
        assert "{topic" not in getattr(TEXTS, key)


@pytest.mark.parametrize(
    "text", ["ไม่เข้าใจ arithmetic progression", "geometric progression คืออะไร", "progressive"]
)
def test_TM11_a_longer_english_word_is_not_a_request(text: str):
    # self-review: a Latin phrase is a whole word (spec §2.1 item 3), so the math term
    # "progression" never takes the message away from the tutor or the check
    assert asks_progress(text, PHRASES) is False
    assert asks_progress("ขอดูprogressหน่อย", PHRASES) is True
