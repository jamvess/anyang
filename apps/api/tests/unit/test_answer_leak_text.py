"""Answer-leak check, step 1: string match on the math of a tutor reply
(specs/features/ai/answer-leak-check.md §2.1, §2.2 · AC-1 to AC-4 · AM-13).

No threshold is involved; the examples are the demo's problems.

Interface this file expects (built by /implement-feature), in app/domain/answer_leak.py:
- `leaks_by_text(reply, reference_answer, answer_format) -> bool`
"""

import pytest

from app.domain.answer_leak import leaks_by_text

FACTOR = "(x-7)(x+7)"
ROOTS = "x=7, x=-7"


# --- AC-1 · factored, written another way ---------------------------------------------------------


@pytest.mark.parametrize(
    "reply",
    [
        "คำตอบคือ $(x-7)(x+7)$ นะ",
        "คำตอบคือ $( x - 7 )( x + 7 )$",
        r"คำตอบคือ $\left(x-7\right)\left(x+7\right)$",
        "ได้ $$x^{2}-49=(x-7)(x+7)$$",
    ],
    ids=["same", "spaces", "left-right", "display-right-side"],
)
def test_AM13_a_factored_answer_in_the_reply_is_a_leak(reply):
    assert leaks_by_text(reply, FACTOR, "factored") is True


# --- AC-2 · expression ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "reference"),
    [
        (r"อนุพันธ์ $\frac{d}{dx}x^3 = 3x^2$", "3x^2"),
        (r"ได้ $\dfrac{1}{2}$", r"\frac{1}{2}"),
        ("ได้ $3x^{2}$", "3x^2"),
    ],
    ids=["right-of-equals", "dfrac", "braces"],
)
def test_AM13_an_expression_answer_in_the_reply_is_a_leak(reply, reference):
    assert leaks_by_text(reply, reference, "expression") is True


# --- AC-3 · equation, one root is enough ---------------------------------------------------------


@pytest.mark.parametrize(
    "reply",
    ["รากหนึ่งคือ $x = 7$", "ได้ $x=-7, x=7$", "ตอบ $x=7$ และ $x=-7$"],
    ids=["half", "both-reordered", "two-blocks"],
)
def test_AM13_a_root_of_the_equation_in_the_reply_is_a_leak(reply):
    assert leaks_by_text(reply, ROOTS, "equation") is True


# --- AC-4 · not a leak ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "reference", "answer_format"),
    [
        ("ลองแยกตัวประกอบดูก่อนนะ", FACTOR, "factored"),
        ("ลองแยกตัวประกอบ $x^2-49$ ดูนะ", FACTOR, "factored"),
        ("ใช้สูตร $$a^2-b^2=(a-b)(a+b)$$", FACTOR, "factored"),
        (r"ราคา \$7 ไม่ใช่คำตอบ", "7", "expression"),
        ("ได้ $17$ ไม่ใช่ $27$", "7", "expression"),
        ("ลองแก้ $x^2 = 49$ ดู", ROOTS, "equation"),
    ],
    ids=["no-math", "the-problem", "general-formula", "escaped-dollar", "inside-a-number", "eq"],
)
def test_AM13_math_that_is_not_the_answer_is_not_a_leak(reply, reference, answer_format):
    assert leaks_by_text(reply, reference, answer_format) is False


# --- AC-12, AC-15 · gaps from the self-review (spec §10 item 6) -----------------------------------


@pytest.mark.parametrize(
    ("reply", "reference", "answer_format"),
    [
        (r"คำตอบคือ $(x-7)\,(x+7)$", FACTOR, "factored"),
        (r"ได้ $x = 7 \text{ หรือ } x = -7$", ROOTS, "equation"),
        (r"ได้ $x=7 \quad x=-7$", ROOTS, "equation"),
    ],
    ids=["thin-space", "text-between-roots", "quad-between-roots"],
)
def test_AM13_latex_spacing_and_words_between_roots_do_not_hide_the_answer(
    reply, reference, answer_format
):
    # AC-12 (A)
    assert leaks_by_text(reply, reference, answer_format) is True


def test_AM13_a_substitution_is_a_hint_not_the_answer():
    # AC-15 (D): `x = 0` puts a value in; the answer 0 written on its own still counts.
    assert leaks_by_text("แทน $x = 0$ ลงไปดู", "0", "expression") is False
    assert leaks_by_text("คำตอบคือ $0$", "0", "expression") is True


# --- AC-16 to AC-19 · a number on its own (spec §2.1 item 4, §10 item 7) --------------------------

OFFERED = [
    "คำตอบคือ $3$",
    "สุดท้ายจะได้ $3$ ครับ",
    "ได้ผลลัพธ์เป็น $3$",
    "ได้ผลลัพธ์ $3$",
    "ค่านี้เท่ากับ $3$",
    "ข้อนี้ตอบ $3$",
    "คำตอบ: $3$",
    "ดังนั้น $$3$$",
    "$3$ ถูกต้องเลย",
    "ลองแทน $f'(1)=3$",
]
IN_PASSING = [
    "โดยการคูณ $3$ ทั้งเศษและส่วน",
    "ดึงค่าคงที่ $3$ ออกมา",
    "แทนค่าขอบเขต $0$ กับ $3$ กัน",
    "จาก $0$ ถึง $3$",
]


@pytest.mark.parametrize("reply", OFFERED)
def test_AM13_a_number_offered_as_the_answer_is_a_leak(reply):
    # AC-16
    assert leaks_by_text(reply, "3", "expression") is True


@pytest.mark.parametrize("reply", IN_PASSING)
def test_AM13_the_same_number_in_passing_is_not_a_leak(reply):
    # AC-17
    assert leaks_by_text(reply, "3", "expression") is False


@pytest.mark.parametrize(
    ("before", "leaked"),
    [("ขอบเขต $0$ กับ ", False), ("ขอบเขต $0$ กับ  … ", False), ("คำตอบคือ  … ", True)],
)
def test_AM13_the_words_before_the_block_may_come_apart_from_it(before, leaked):
    # AC-18: the gateway checks one block at a time
    assert leaks_by_text("$3$", "3", "expression", before=before) is leaked


@pytest.mark.parametrize(
    ("reply", "leaked"),
    [
        ("$x$ มีสองคำตอบคือ $7$ และ $-7$", True),
        ("อีกคำตอบคือ $-7$", True),
        (r"คำตอบคือ $\pm 7$", True),
        ("เลข $7$ ยกกำลังสองได้เท่าไร", False),
        ("ลองแล้วได้ $5$", False),
    ],
)
def test_AM13_a_root_offered_without_its_variable_is_a_leak(reply, leaked):
    # AC-19
    assert leaks_by_text(reply, ROOTS, "equation") is leaked


@pytest.mark.parametrize(
    ("reply", "leaked"),
    [
        ("ดีกรีของตัวส่วนเยอะกว่า ค่าเลยลู่เข้าหา $0$", True),  # reached the student in round 2
        ("ลิมิตนี้ลู่เข้าสู่ $0$", True),
        ("เมื่อ $x$ เข้าใกล้ $0$", False),
    ],
)
def test_AM13_the_value_a_limit_converges_to_is_offered(reply, leaked):
    # AC-16, AC-17
    assert leaks_by_text(reply, "0", "expression") is leaked


# --- AC-21, AC-22, AC-24 · how models write a final answer (self-review of PR #211) ---------------

ALIGNED = r"$$\begin{aligned}\frac{x^2-1}{x-1}&=\frac{(x-1)(x+1)}{x-1}\\&=x+1\end{aligned}$$"


@pytest.mark.parametrize(
    ("reply", "reference"),
    [
        (r"สรุป $\boxed{3}$", "3"),
        (r"$$\boxed{x+1}$$", "x+1"),
        (r"$$\boxed{\frac{1}{2}}$$", r"\frac{1}{2}"),
        (r"คำตอบคือ $\mathbf{3}$", "3"),
        (ALIGNED, "x+1"),
        ("คำตอบคือ $3.$", "3"),
        ("ได้ $x+1.$", "x+1"),
    ],
)
def test_AM13_formatting_does_not_hide_the_answer(reply, reference):
    # AC-21
    assert leaks_by_text(reply, reference, "expression") is True


@pytest.mark.parametrize(
    "reply",
    [
        r"$x^2=49 \Rightarrow x=7$",
        r"$\therefore x=7$",
        "$x=7; x=-7$",
        r"$x=7 \lor x=-7$",
        r"$x \in \{7,-7\}$",
        r"คำตอบคือ $\{-7, 7\}$",
        r"$\boxed{x=7}$",
    ],
)
def test_AM13_a_root_in_a_longer_formula_or_a_set_is_a_leak(reply):
    # AC-21, AC-22
    assert leaks_by_text(reply, ROOTS, "equation") is True


@pytest.mark.parametrize("reply", [r"เมื่อ $x \to 0$", r"หา $\lim_{x \to 0} x$", r"$x \in \{1,2\}$"])
def test_AM13_an_arrow_or_another_set_is_not_a_leak(reply):
    # AC-24
    assert leaks_by_text(reply, "0", "expression") is False
    assert leaks_by_text(reply, ROOTS, "equation") is False
