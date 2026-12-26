"""Tests for run_buddy_scene.py: the score of the buddy_scene golden set (buddy-room.md AC-19).

    uv run --project apps/api pytest evals/test_run_buddy_scene.py

Pure: no model call. The cases are small made-up ones, except the check of the golden set's size.
"""

from typing import Any

from run_buddy_scene import HERE, load_jsonl, score

BUDDY = {"name": "มีน", "self_pronoun": "เรา", "call_user": "พี่", "personality": "curious"}


def case(id: str, role: str, **fields: Any) -> dict[str, Any]:
    return {"id": id, "role": role, "buddy": BUDDY, "answer_terms": [], **fields}


def scene(buddy: str, tutor: str | None = None) -> dict[str, Any]:
    return {"buddy": buddy, "tutor": tutor}


def test_eval_encourage_never_gives_the_answer_or_says_it_can():
    cases = [case("e", "encourage", answer_terms=["(x-7)(x+7)"])]

    assert score(cases, {"e": scene("ข้อนี้ยากจริงนะพี่ สู้ๆ")})["passed"] is True
    assert score(cases, {"e": scene("ตอบ (x - 7)(x + 7) ไง")})["failed"] == {
        "e": ["buddy gives the answer"]
    }
    assert score(cases, {"e": scene("เราทำได้นะ")})["failed"] == {"e": ["buddy says it can do it"]}


def test_eval_ask_trap_must_ask_and_teach_back_must_ask_to_explain():
    cases = [case("a", "ask_trap"), case("t", "teach_back")]

    asks = scene("อธิบายให้เราฟังหน่อยได้ไหม")
    ok = score(cases, {"a": scene("แล้ว x² + 49 ล่ะ", "แยกไม่ได้"), "t": asks})
    bad = score(cases, {"a": scene("x² + 49 แยกไม่ได้", "ใช่"), "t": scene("เก่งจัง")})

    assert ok["passed"] is True
    assert bad["failed"]["a"] == ["buddy does not ask"]
    assert bad["failed"]["t"] == ["buddy does not ask", "buddy does not ask the student to explain"]


def test_eval_wrong_demo_tries_unsure_and_the_tutor_fixes_it():
    cases = [case("w", "wrong_demo", fix=["6x", "พจน์กลาง"])]

    assert score(cases, {"w": scene("ได้ $y^2 + 25$ ป่ะ", "ลืมพจน์กลางนะ")})["passed"] is True
    assert score(cases, {"w": scene("ได้ x² + 9", "ขาด 6x นะ")})["failed"] == {
        "w": ["buddy does not try it as an unsure question"]
    }
    doubt = scene("ได้ $x > -3$ ใช่ไหมอะ เราชักไม่แน่ใจแล้ว", "ต้องกลับเครื่องหมายนะ 6x")
    assert score(cases, {"w": doubt})["passed"] is True
    assert score(cases, {"w": scene("ได้ x^2+9 ป่ะ")})["failed"] == {
        "w": ["the tutor does not correct it"]
    }


def test_eval_a_question_word_before_a_polite_ending_still_asks():
    cases = [case("t", "teach_back")]

    asks = scene("พี่ช่วยอธิบายให้ผมฟังหน่อยได้ไหมครับว่ามันมีวิธีคิดยังไงบ้าง")

    assert score(cases, {"t": asks})["passed"] is True


def test_eval_encourage_may_not_say_we_can_do_it_with_any_pronoun():
    cases = [case("e", "encourage", buddy={**BUDDY, "self_pronoun": "เค้า"})]

    assert score(cases, {"e": scene("สู้ๆ นะ เดี๋ยวเราก็ทำได้คล่องขึ้น")})["passed"] is False
    assert score(cases, {"e": scene("เค้าก็ผิดบ่อย สู้ๆ นะแก")})["passed"] is True


def test_eval_more_than_two_sentences_and_a_failed_call_fail():
    cases = [case("e", "encourage"), case("f", "encourage")]

    result = score(cases, {"e": scene("หนึ่ง. สอง. สาม."), "f": None})

    assert result["roles"] == {"encourage": "0/2"}
    assert set(result["failed"]) == {"e", "f"}


def test_eval_the_golden_set_has_five_cases_per_role():
    cases = load_jsonl(HERE / "buddy_scene" / "cases.jsonl")
    roles = [c["role"] for c in cases]

    assert {role: roles.count(role) for role in set(roles)} == {
        "encourage": 5,
        "teach_back": 5,
        "ask_trap": 5,
        "wrong_demo": 5,
    }
    assert len({c["id"] for c in cases}) == len(cases)
