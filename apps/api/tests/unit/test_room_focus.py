"""The `focus` of the greeting: the chosen topic, its reason and a new mode
(specs/features/planner/planner-room.md §2.4 · AC-10).

Pure function, no I/O. The texts are the tables of spec §2.4.

Interface these tests expect (to be built by /implement-feature):
- `app.domain.room.focus_text(topic, level, reason_code, *, reason_topic=None, new_mode=None)`:
  the old three parts, then the reason, then the mode text when `new_mode` is given
"""

import uuid

import pytest

from app.domain.room import TopicFacts, focus_text

LIMIT = TopicFacts(uuid.uuid4(), "ลิมิต", 1, 3, "confirmed", "doc")
BASE = "ลิมิต · ความสำคัญ 3/3 · ยังไม่เริ่ม"


@pytest.mark.parametrize(
    ("reason_code", "reason"),
    [
        ("next_in_order", "หัวข้อถัดไปตามลำดับ"),
        ("continue_topic", "ทำต่อจากครั้งก่อนให้จบ"),
        ("triage_focus", "เวลาเหลือน้อย เน้นหัวข้อสำคัญ"),
        ("final_review", "ทวนก่อนสอบ"),
        ("all_passed", "ผ่านครบแล้ว ทวนหัวข้อที่ยังแม่นน้อยที่สุด"),
        ("self_rating_check", "เช็คดาวที่ให้ตัวเอง"),
    ],
    ids=lambda value: value if value.isascii() else "",
)
def test_TM02_focus_gives_the_reason_of_the_choice(reason_code: str, reason: str):
    assert focus_text(LIMIT, "not_started", reason_code) == f"{BASE} · {reason}"


def test_TM17_TM02_a_review_says_its_round_is_due():
    # review-due.md §2.4 · AC-10 (a row added; the rows above are unchanged)
    text = focus_text(LIMIT, "passed", "review_due")

    assert text == "ลิมิต · ความสำคัญ 3/3 · ผ่าน · ถึงรอบทบทวน"


def test_SM02_TM02_a_prerequisite_names_the_topic_that_needs_it():
    text = focus_text(LIMIT, "not_started", "prerequisite_first", reason_topic="อนุพันธ์")

    assert text == f"{BASE} · ต้องใช้ก่อนเรียน อนุพันธ์"


@pytest.mark.parametrize(
    ("mode", "note"),
    [
        ("normal", "เวลาพอแล้ว กลับมาทำตามลำดับครบทุกหัวข้อ"),
        ("tight", "เวลาเริ่มน้อย ขอย้ายหัวข้อสำคัญน้อยไปท้าย"),
        ("triage", "เวลาเหลือน้อย ทำเฉพาะหัวข้อสำคัญ ข้ามหัวข้อสำคัญน้อยไปก่อน"),
        ("final", "ใกล้สอบแล้ว ไม่เปิดหัวข้อใหม่ ทวนหัวข้อสำคัญมาก"),
    ],
    ids=lambda value: value if value.isascii() else "",
)
def test_TM18_focus_tells_the_new_mode(mode: str, note: str):
    text = focus_text(LIMIT, "not_started", "next_in_order", new_mode=mode)

    assert text == f"{BASE} · หัวข้อถัดไปตามลำดับ · {note}"


def test_TM02_focus_names_no_other_topic_and_no_plan():
    text = focus_text(LIMIT, "developing", "next_in_order")

    assert text == "ลิมิต · ความสำคัญ 3/3 · กำลังดี · หัวข้อถัดไปตามลำดับ"


# --- park-return.md §2.5 · AC-17 (rows added; the tests above are unchanged) ---------------------


def test_TM19_TM02_a_returned_topic_says_it_was_set_aside():
    text = focus_text(LIMIT, "weak", "park_return")

    assert text == "ลิมิต · ความสำคัญ 3/3 · อ่อน · กลับมาทำเรื่องที่พักไว้"


def test_TM19_TM02_a_pushed_prerequisite_names_the_parked_topic():
    text = focus_text(LIMIT, "not_started", "park_prerequisite", reason_topic="อนุพันธ์")

    assert text == f"{BASE} · ทวนพื้นฐานก่อนกลับไปทำ อนุพันธ์"
