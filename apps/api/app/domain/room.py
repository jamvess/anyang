"""Pure rules of the tutor room on the database (specs/features/tutor/room-sessions-db.md).

No I/O: the room header names (§2.5), the greeting from config/messages.yaml (§2.8) and which
saved messages reach tutor_reply as the conversation (§2.7 item 3).
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.settings import RoomGreetingConfig

# user_name when the user has no nickname (api.md v1.15). User-facing, so Thai.
FALLBACK_USER_NAME = "คุณ"

# A saved chat line: ("user" | "tutor", text).
ChatLine = tuple[str, str]


@dataclass(frozen=True)
class BuddyFacts:
    enabled: bool
    params: Mapping[str, Any] | None


@dataclass(frozen=True)
class RoomNames:
    user_name: str
    tutor_name: str
    buddy_name: str | None
    has_nickname: bool = False  # the greeting needs this, not a compare with FALLBACK_USER_NAME


def _name(params: Any) -> str | None:
    # params is any non-null jsonb (data-model.md): only an object can carry a name; anything
    # else falls back like a missing name instead of a 500 (spec §2.2).
    if not isinstance(params, Mapping):
        return None
    value = params.get("name")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def room_names(
    *,
    nickname: str | None,
    tutor_params: Mapping[str, Any] | None,
    buddy: BuddyFacts | None,
    preset_tutor_name: str,
) -> RoomNames:
    """§2.5: nickname or "คุณ"; the latest tutor profile's name or the first preset's; the
    buddy's name only while it is enabled."""
    has_nickname = bool(nickname and nickname.strip())
    user_name = nickname.strip() if nickname and has_nickname else FALLBACK_USER_NAME
    buddy_name = _name(buddy.params) if buddy and buddy.enabled else None
    return RoomNames(
        user_name=user_name,
        tutor_name=_name(tutor_params) or preset_tutor_name,
        buddy_name=buddy_name,
        has_nickname=has_nickname,
    )


def greeting_text(
    templates: RoomGreetingConfig, *, user_name: str | None, prep_name: str, days_left: int
) -> str:
    """§2.8: hello + exam line + invite. ``user_name`` None means no nickname. Values are
    inserted as text: only the templates (ours, checked at load) are format strings."""
    if user_name is None:
        hello = templates.hello_anonymous.format()
    else:
        hello = templates.hello_named.format(user_name=user_name)
    if days_left >= 1:
        exam = templates.days_left_many.format(days_left=days_left, prep_name=prep_name)
    elif days_left == 0:
        exam = templates.exam_today.format(prep_name=prep_name)
    else:
        exam = templates.exam_passed.format(prep_name=prep_name)
    return f"{hello} {exam} {templates.invite.format()}"


def recent_turns(lines: Sequence[ChatLine], turns: int) -> list[ChatLine]:
    """The lines of the last ``turns`` turns, oldest first. A turn starts at each user line;
    tutor lines before the first user line (the greeting) are a turn of their own
    (demo-room.md §2 E)."""
    grouped: list[list[ChatLine]] = []
    for role, text in lines:
        if role == "user" or not grouped:
            grouped.append([])
        grouped[-1].append((role, text))
    return [line for turn in grouped[-turns:] for line in turn] if turns > 0 else []


# --- the topic of the session and its problem (specs/features/tutor/room-problems-db.md) ------

# Level names as the progress card and the greeting say them (demo-room.md §2 F).
LEVEL_NAMES = {
    "not_started": "ยังไม่เริ่ม",
    "weak": "อ่อน",
    "developing": "กำลังดี",
    "passed": "ผ่าน",
}

_MATH = re.compile(r"\$\$(.+?)\$\$|\$([^$]+)\$", re.DOTALL)
# Characters that mean something in LaTeX text mode, as KaTeX writes them inside \text{}.
_TEXT_ESCAPES = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "%": r"\%",
    "#": r"\#",
    "&": r"\&",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
    "$": r"\$",
}


@dataclass(frozen=True)
class TopicFacts:
    """A topic of the prep as the room needs it (`topics` row)."""

    id: UUID
    name: str
    order_index: int
    importance: int | None
    status: str  # draft | confirmed | excluded
    origin: str
    signal_r: float = 0.0
    # the topics this one needs first (`topics.prereq_ids` · planner-room.md §2.1 item 1)
    prereq_ids: tuple[UUID, ...] = ()


def importance_text(importance: int) -> str:
    """topics.importance 0-3 for open_session v3 (self-rating-stars.md §7)."""
    return f"ความสำคัญ {importance}/3"


# The planner's reason_code in words for the greeting (planner-room.md §2.4 · TM-02). Given to
# the model as `focus`, not sent to the user as is; `prerequisite_first` names its topic.
REASON_TEXTS = {
    "next_in_order": "หัวข้อถัดไปตามลำดับ",
    "continue_topic": "ทำต่อจากครั้งก่อนให้จบ",
    "prerequisite_first": "ต้องใช้ก่อนเรียน {topic}",
    "triage_focus": "เวลาเหลือน้อย เน้นหัวข้อสำคัญ",
    "final_review": "ทวนก่อนสอบ",
    "all_passed": "ผ่านครบแล้ว ทวนหัวข้อที่ยังแม่นน้อยที่สุด",
    "self_rating_check": "เช็คดาวที่ให้ตัวเอง",
    "review_due": "ถึงรอบทบทวน",  # review-due.md §2.4
    "park_return": "กลับมาทำเรื่องที่พักไว้",  # park-return.md §2.5
    "park_prerequisite": "ทวนพื้นฐานก่อนกลับไปทำ {topic}",
}

# What a new mode means, said once when it changes (planner-room.md §2.4 · TM-18).
MODE_TEXTS = {
    "normal": "เวลาพอแล้ว กลับมาทำตามลำดับครบทุกหัวข้อ",
    "tight": "เวลาเริ่มน้อย ขอย้ายหัวข้อสำคัญน้อยไปท้าย",
    "triage": "เวลาเหลือน้อย ทำเฉพาะหัวข้อสำคัญ ข้ามหัวข้อสำคัญน้อยไปก่อน",
    "final": "ใกล้สอบแล้ว ไม่เปิดหัวข้อใหม่ ทวนหัวข้อสำคัญมาก",
}


def focus_text(
    topic: TopicFacts,
    level: str,
    reason_code: str | None = None,
    *,
    reason_topic: str | None = None,
    new_mode: str | None = None,
) -> str:
    """The short reason of the choice for the greeting (room-problems-db.md §2.2 item 4 ·
    TM-02): name, importance and level, then the planner's reason and, once, a new mode
    (planner-room.md §2.4). Never the other topics or a plan."""
    # "ความสำคัญ n/3", never "ดาว": the card's stars are mastery now (self-rating-stars.md §7)
    parts = [topic.name, importance_text(topic.importance or 0), LEVEL_NAMES[level]]
    if reason_code is not None:
        parts.append(REASON_TEXTS[reason_code].format(topic=reason_topic or ""))
    if new_mode is not None:
        parts.append(MODE_TEXTS[new_mode])
    return " · ".join(parts)


def text_latex_of(text: str) -> str:
    """One line of LaTeX for the problem card from text with `$…$` math: the words go in
    `\\text{}` (§10 item 4 · `problems` has no text_latex column)."""
    out: list[str] = []
    end = 0
    for match in _MATH.finditer(text):
        _add_text(out, text[end : match.start()])
        out.append((match.group(1) or match.group(2)).strip())
        end = match.end()
    _add_text(out, text[end:])
    return " ".join(out)


def _add_text(out: list[str], words: str) -> None:
    if words.strip():
        escaped = "".join(_TEXT_ESCAPES.get(char, char) for char in words)
        out.append(rf"\text{{{escaped}}}")


_LATEX_COMMAND = re.compile(r"\\[A-Za-z]+")
_LETTER = re.compile(r"[A-Za-z]")
_SPACE = re.compile(r"\s+")
# A variable on the left, no letter on the right once LaTeX commands are gone (`x = -\frac{2}{3}`).
_SOLVED = re.compile(r"^\s*[A-Za-z]\s*=\s*(?:[^A-Za-z\\]|\\[A-Za-z]+)*$")


def poses_a_problem(expression: str, reference_answer: str) -> bool:
    """§2.3 item 4 (found in the live run, 13 Nov): `expression` must be the problem, not its
    answer worked out by the model, or SymPy would only check arithmetic (`5 + 1` = `6`). So it
    keeps a variable once the LaTeX commands are taken out, and is not the answer itself."""
    if _SPACE.sub("", expression) == _SPACE.sub("", reference_answer):
        return False
    if all(_SOLVED.match(part) for part in expression.split(",")):
        return False  # `x=3, x=2`: solutions, not an equation to solve
    return bool(_LETTER.search(_LATEX_COMMAND.sub("", expression)))


# Ways to write the same LaTeX (self-review PR #133): sizes of a fraction, `\left`/`\right`,
# `\limits`, and braces around one character after `^` or `_` (`x^{2}` is `x^2`).
_SAME_LATEX = (
    (re.compile(r"\\[dt]frac"), r"\\frac"),
    (re.compile(r"\\(?:left|right)(?![A-Za-z])|\\limits"), ""),
    (re.compile(r"([\^_])\{(\\?[A-Za-z0-9])\}"), r"\1\2"),
)
# Spaces, and the zero-width ones that Thai text can carry.
_ANY_SPACE = re.compile(r"[\s​‌‍﻿]+")


def _plain(math: str) -> str:
    math = _ANY_SPACE.sub("", math)
    for pattern, replacement in _SAME_LATEX:
        math = pattern.sub(replacement, math)
    return math


def _math_of(text: str) -> str:
    return "".join(_plain(m.group(1) or m.group(2)) for m in _MATH.finditer(text))


def same_problem(text: str, other: str) -> bool:
    """§2.3 item 4 (v2 · PR #133): two problem texts ask the same thing when all their `$…$`
    math is the same once spaces and other ways to write the same LaTeX are taken out (other
    words around it do not make a new problem) or, when neither has math, their whole text is
    the same without spaces."""
    math, other_math = _math_of(text), _math_of(other)
    if math or other_math:
        return math == other_math
    return _ANY_SPACE.sub("", text) == _ANY_SPACE.sub("", other)


# --- the result of a session (specs/features/tutor/session-end-db.md §2.2) -------------------


@dataclass(frozen=True)
class TopicResult:
    name: str
    answers: int
    right: int
    level: str  # not_started | weak | developing | passed


@dataclass(frozen=True)
class SessionResult:
    topics: list[TopicResult]
    answers: int
    right: int


def session_result(
    answers: Sequence[tuple[UUID, bool]],
    topics: Sequence[TopicFacts],
    levels: Mapping[UUID, str],
) -> SessionResult:
    """§2.2: the checked answers ``(topic_id, is_correct)`` of the session, per topic of the
    prep (answers of other topics are left out), most answers first, then `order_index`. The
    level is the one of `topic_progress` now (no row = not started)."""
    by_id = {t.id: t for t in topics}
    counts: dict[UUID, list[int]] = {}
    for topic_id, is_correct in answers:
        if topic_id in by_id:
            count = counts.setdefault(topic_id, [0, 0])
            count[0] += 1
            count[1] += int(is_correct)
    ordered = sorted(counts, key=lambda tid: (-counts[tid][0], by_id[tid].order_index))
    results = [
        TopicResult(by_id[tid].name, counts[tid][0], counts[tid][1], levels.get(tid, "not_started"))
        for tid in ordered
    ]
    return SessionResult(results, sum(r.answers for r in results), sum(r.right for r in results))


def topics_text(result: SessionResult) -> str | None:
    """One line per topic for `session_summary` (§2.3 item 1); None when nothing was answered."""
    if not result.topics:
        return None
    return "\n".join(
        f"{t.name} · ตอบ {t.answers} ครั้ง ถูก {t.right} · ระดับตอนนี้ {LEVEL_NAMES[t.level]}"
        for t in result.topics
    )


def totals_text(result: SessionResult) -> str:
    return f"ตอบ {result.answers} ครั้ง ถูก {result.right}"
