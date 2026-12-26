"""Asking for progress in the middle of a session: whether a message asks for it, and the short
summary that follows the card (specs/features/tutor/progress-mid-session.md §2.1, §2.3 · TM-11).

Pure functions: the phrases and the templates come from config/messages.yaml (`room.*`)."""

import math
import re
from collections.abc import Sequence

from app.settings import RoomTextsConfig

# Whitespace and the zero-width characters Thai keyboards put between words (§2.1 item 2).
_GAPS = re.compile(r"[\s\u200b\u200c\u200d\u2060\ufeff]+")


def _normal(text: str, gap: str = "") -> str:
    return _GAPS.sub(gap, text).casefold().strip()


def _contains(message: str, spaced: str, phrase: str) -> bool:
    """§2.1 item 3: a Thai phrase anywhere in the text without spaces (Thai has no spaces
    between words); a Latin phrase only as whole words, so "progression" is not "progress"
    (self-review)."""
    if phrase.isascii():
        words = re.escape(_normal(phrase, " "))
        return re.search(rf"(?<![a-z0-9]){words}(?![a-z0-9])", spaced) is not None
    return _normal(phrase) in message


def asks_progress(text: str, phrases: Sequence[str]) -> bool:
    """§2.1 item 3: the message contains one of the phrases, ignoring case and spaces."""
    message, spaced = _normal(text), _normal(text, " ")
    return any(_normal(p) and _contains(message, spaced, p) for p in phrases)


def readiness_percent(readiness: float) -> int:
    """The readiness as the card shows it: `Math.round(readiness * 100)` (half up · AC-4)."""
    return math.floor(readiness * 100 + 0.5)


def progress_summary(
    *,
    days_left: int,
    passed: int,
    total: int,
    readiness: float,
    pending: bool,
    texts: RoomTextsConfig,
) -> str:
    """§2.3: the numbers of the card in one line, never a topic or the plan (TM-02); while a
    problem is pending, the way back to it."""
    values = {"passed": passed, "total": total, "readiness": readiness_percent(readiness)}
    if days_left <= 0:
        line = texts.progress_summary_exam_day.format(**values)
    else:
        line = texts.progress_summary.format(**values, days=days_left)
    return f"{line} {texts.progress_back_to_problem}" if pending else line
