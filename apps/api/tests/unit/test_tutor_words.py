"""Code takes the gendered endings and the extra emoji out of what the tutor says
(specs/features/tutor/tutor-persona-prompts.md §2.5 · AC-16 to AC-18 · UM-03).

The filter is pure and gets the reply in chunks; the rest goes through the router with the fakes
of test_tutor_persona_room.py.
"""

import uuid
from typing import Any

import pytest

from app.ai.gateway import AIProviderError
from app.domain.tutor_words import TutorWords, emoji_allowed
from app.services.tutor_turn import DEGRADE_TEXT, tutor_stream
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
    ("ลองดูนะคะเนื่องจากง่าย", "ลองดูนะเนื่องจากง่าย"),  # not คะเน
    ("ข้อนี้นะคะเน้นสูตร", "ข้อนี้นะเน้นสูตร"),
    ("เก่งมากคะยอดเยี่ยม", "เก่งมากยอดเยี่ยม"),  # not คะยั้นคะยอ
]
KEPT = [
    "คะแนนข้อนี้",
    "ได้เท่านี้นะคะแนนดีเลย",
    "ลองคะเนดูก่อน",
    "คะนอง คะน้า คะมำ คะยั้นคะยอ",
    "แคะออกมา",
    "ไปเล่นโยคะกัน",
    "แม่คะนิ้ง คะนึงถึง",
    "ข้อ 1 ได้ 25 คะแนน → ไปต่อ",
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
        ("⏰ เหลือ 12 วัน 😀", "⏰ เหลือ 12 วัน ", " เหลือ 12 วัน "),
        ("‼️ดู⬆️", "‼️ดู", "ดู"),
        ("1️⃣ แยก 2️⃣ ตัด", "1 แยก 2 ตัด", "1 แยก 2 ตัด"),  # the number stays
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


@pytest.mark.parametrize("size", [1, 2, 3, 99])
@pytest.mark.parametrize("name", ["คุณครับ", "คะนิ้ง", "จ้ะจ๋า"])
def test_UM08_a_name_the_user_chose_is_said_whole(name: str, size: int) -> None:
    """§2.5 item 6: only the name is kept, not the ending after it."""
    words = TutorWords(emoji=False, names=[name, "none"])
    text = f"สวัสดี{name}ครับ ลองดูนะคะ"
    chunks = [text[at : at + size] for at in range(0, len(text), size)]
    said = "".join([*(words.feed(chunk) for chunk in chunks), words.flush()])
    assert said == f"สวัสดี{name} ลองดูนะ"


class OneReply:
    """A gateway whose model writes ``chunks``."""

    def __init__(self, *chunks: str) -> None:
        self._chunks = chunks

    async def stream(self, purpose: str, input: Any, guard: Any = None):
        for chunk in self._chunks:
            yield chunk


async def streamed(*chunks: str, **inputs: str) -> str:
    return "".join([c async for c in tutor_stream(OneReply(*chunks), "tutor_reply", inputs)])


@pytest.mark.parametrize("math", ["$3🙂x^2$", "$3ครับx^2$", "$$3🙂x^2$$"])
@pytest.mark.parametrize("split", [False, True])
async def test_AM13_math_is_shown_as_the_guard_saw_it(math: str, split: bool) -> None:
    """§2.5 item 5: the filter must not finish an answer the guard let through as not one."""
    said = f"ได้ {math} ครับ"
    assert await streamed(*(said if split else [said])) == f"ได้ {math} "


async def test_UM03_two_formulas_do_not_run_together() -> None:
    assert await streamed("ให้ $u=x$ครับ$v=2$ นะ") == "ให้ $u=x$ $v=2$ นะ"
    assert await streamed("ให้ $u=x$", "🙂", "$v=2$") == "ให้ $u=x$ $v=2$"


async def test_UM08_the_names_come_from_the_prompt_inputs() -> None:
    assert await streamed("น้องคะนิ้งนะคะ", user_name="คะนิ้ง") == "น้องคะนิ้งนะ"


@pytest.mark.parametrize("said", ["😊", "ครับ", " 😊 "])
async def test_AI02_a_reply_with_nothing_left_counts_as_no_text(said: str) -> None:
    """§2.5 item 7, as a stream with no text at all."""
    with pytest.raises(AIProviderError):
        await streamed(said)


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


def test_UM03_an_empty_reply_becomes_the_degrade_text(room: Room) -> None:
    room.script(typed_answer=[NOT_AN_ANSWER], tutor_reply=["😊"])

    events = room.say("ขอบคุณ")

    assert tokens(events) == DEGRADE_TEXT
    assert saved(room.repo) == []


def test_UM03_a_room_without_a_persona_shows_no_emoji(client, fake) -> None:
    script(fake, tutor_reply=[SAID])

    events = parse_sse(send(client, uuid.uuid4()).text)

    assert tokens(events) == SHOWN.replace("🎉", "")
    assert requests(fake, "tutor_reply")
