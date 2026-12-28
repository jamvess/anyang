"""Code takes the gendered endings and the extra emoji out of what the tutor says
(specs/features/tutor/tutor-persona-prompts.md §2.5 · AC-16 to AC-18 · UM-03).

The filter is pure and gets the reply in chunks; the rest goes through the router with the fakes
of test_tutor_persona_room.py.
"""

import uuid
from typing import Any

import pytest

from app.domain.tutor_words import TutorWords, emoji_allowed
from tests.unit import test_tutor_persona_room as persona_room
from tests.unit.test_room_answers_db import RIGHT_ROUND, Room
from tests.unit.test_room_problems_api import OPEN, generated, requests, script
from tests.unit.test_room_sessions_api import send
from tests.unit.test_tutor_persona_room import NOT_AN_ANSWER, SAVED, persona
from tests.unit.test_tutor_reply_stream_api import parse_sse
from tests.unit.test_tutor_voice import PRESET
from tests.unit.test_tutor_voice import tutor_voice as voice_of

client = persona_room.client
fake = persona_room.fake
no_retry_sleep = persona_room.no_retry_sleep
repo = persona_room.repo
signed_in = persona_room.signed_in
room = persona_room.room
problems = persona_room.problems


def heard(text: str, emoji: bool = True, size: int | None = None) -> str:
    """The reply after the filter, sent ``size`` characters at a time."""
    words = TutorWords(emoji=emoji)
    size = size or len(text)
    chunks = [text[at : at + size] for at in range(0, len(text), size)]
    return "".join([*(words.feed(chunk) for chunk in chunks), words.flush()])


CUT = [
    ("ลองดูอีกทีนะครับ", "ลองดูอีกทีนะ"),
    ("สวัสดีครับน้องปาล์ม", "สวัสดีน้องปาล์ม"),  # no space after it
    ("ถูกแล้วค่ะ $x^2$ เก่งมากค่ะ", "ถูกแล้ว $x^2$ เก่งมาก"),
    ("ลองดูนะคะ\nบรรทัด 2", "ลองดูนะ\nบรรทัด 2"),
    ("เข้าใจไหมคะน้อง", "เข้าใจไหมน้อง"),
    ("ได้จ้ะ", "ได้"),
    ("แบบนี้ครับ:\n$$x$$", "แบบนี้:\n$$x$$"),
]
KEPT = [
    "คะแนนข้อนี้",
    "ได้เท่านี้นะคะแนนดีเลย",
    "ลองคะเนดูก่อน",
    "คะนอง คะน้า คะมำ คะยั้นคะยอ",
    "แคะออกมา",
    "คิดต่อ จะได้คำตอบ ควรเช็ค",
    "ค",
    "ลองดูอีกที จ",
    "✓ ถูก ✗ ผิด ★★☆",
]


@pytest.mark.parametrize("size", [None, 1, 2, 3])
@pytest.mark.parametrize(("said", "shown"), [*CUT, *((text, text) for text in KEPT)])
def test_UM03_gendered_endings_are_cut_however_the_reply_is_split(
    said: str, shown: str, size: int | None
) -> None:
    """AC-16."""
    assert heard(said, size=size) == shown


@pytest.mark.parametrize("size", [None, 1, 2])
@pytest.mark.parametrize(
    ("said", "on", "off"),
    [
        ("เก่งมาก 🎉", "เก่งมาก 🎉", "เก่งมาก "),
        ("เก่ง🎉มาก🔥", "เก่ง🎉มาก", "เก่งมาก"),
        ("ลุย⚡️🚀", "ลุย⚡️", "ลุย"),  # with a variation selector
        ("ครู👩‍🏫 ดี👍🏽", "ครู👩‍🏫 ดี", "ครู ดี"),  # joined, and with a skin tone
        ("ไทย🇹🇭🎉", "ไทย🇹🇭", "ไทย"),
        ("ไม่มี", "ไม่มี", "ไม่มี"),
    ],
)
def test_UM03_one_emoji_when_on_and_none_when_off(
    said: str, on: str, off: str, size: int | None
) -> None:
    """AC-17."""
    assert heard(said, emoji=True, size=size) == on
    assert heard(said, emoji=False, size=size) == off


def test_UM03_only_what_is_undecided_is_held_back() -> None:
    """§2.5 item 4."""
    words = TutorWords(emoji=False)
    assert words.feed("ลองดูอีกที") == "ลองดูอีกที"
    assert words.feed("นะค") == "นะ"
    assert words.feed("รับ ต่อเลย") == " ต่อเลย"
    assert words.flush() == ""


@pytest.mark.parametrize("on", [True, False])
def test_UM03_emoji_follow_the_style_of_the_tutor(on: bool) -> None:
    """AC-17: the prompt's own inputs decide; without a persona there is none."""
    assert emoji_allowed(voice_of({**SAVED, "emoji": on}, None, PRESET)) is on
    assert emoji_allowed({"message": "emoji: on"}) is False
    assert emoji_allowed({}) is False


# --- in the room (AC-18) ------------------------------------------------------------------------

SAID = ["สวัสดีค", "รับ เก่ง🎉", "มาก🔥นะคะ"]
SHOWN = "สวัสดี เก่ง🎉มากนะ"


def tokens(events: list[tuple[str, Any]]) -> str:
    return "".join(data["text"] for name, data in events if name == "token")


def saved(repo: Any) -> list[str]:
    return [row.content for rows in repo.messages.values() for row in rows if row.role == "tutor"]


def test_UM03_a_reply_is_shown_and_saved_without_them(room: Room) -> None:
    room.repo.profile = persona()
    room.script(typed_answer=[NOT_AN_ANSWER], tutor_reply=[SAID])

    events = room.say("เริ่มยังไง")

    assert tokens(events) == SHOWN
    assert saved(room.repo) == [SHOWN]


def test_UM03_an_explanation_is_shown_and_saved_without_them(room: Room) -> None:
    room.repo.profile = persona()
    round_ = {**RIGHT_ROUND, "explain_check": [SAID]}
    room.script(**round_, generate_problem=[generated()])

    events = room.say("คำตอบ")

    assert tokens(events).startswith(SHOWN)
    assert saved(room.repo)[0] == SHOWN


def test_UM03_the_greeting_is_shown_and_saved_without_them(signed_in, problems, fake, repo) -> None:
    repo.profile = persona()
    script(fake, generate_problem=[generated()], open_session=[SAID])

    events = parse_sse(signed_in.post(OPEN).text)

    assert tokens(events) == SHOWN
    assert saved(repo) == [SHOWN]


def test_UM03_a_room_without_a_persona_shows_no_emoji(client, fake) -> None:
    script(fake, tutor_reply=[SAID])

    events = parse_sse(send(client, uuid.uuid4()).text)

    assert tokens(events) == SHOWN.replace("🎉", "")
    assert requests(fake, "tutor_reply")
