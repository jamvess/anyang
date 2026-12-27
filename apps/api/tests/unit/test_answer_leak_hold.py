"""Holding the math of a streamed reply until it is complete
(specs/features/ai/answer-leak-stream.md §2.2 · AC-1 to AC-4 · AM-13).

Pure: no gateway, no SymPy. The rule for what a math block is stays the checker's `_MATH`.

Interfaces these tests expect (to be built by /implement-feature):
- app/ai/guards.py: `MathHold()` with `feed(chunk) -> list[Piece]` (what may go on now) and
  `finish() -> list[Piece]` (what is left when the model stops)
- `Piece(text, check)`: `text` as the model wrote it; `check` is None outside math, else the
  closed math block to check (an unclosed one gets its closing sign there, not in `text`)
"""

import pytest

from app.ai.guards import MathHold, Piece
from app.domain.answer_leak import _MATH, math_parts

TEXTS = [
    "ไม่มีสูตรเลย",
    r"ลองแยก $x^2-49$ ดูนะ แล้วใช้ $$a^2-b^2=(a-b)(a+b)$$ ต่อ",
    r"ราคา \$5 กับ $x$ และ \$7",
    r"$\frac{1}{2}$$x$",  # two blocks side by side
    r"บรรทัดใหม่ \\ แล้ว $y=\$3$ จบ\ ",
    "$$x$$",
]


def run(chunks: list[str]) -> list[Piece]:
    hold = MathHold()
    pieces = [piece for chunk in chunks for piece in hold.feed(chunk)]
    return pieces + hold.finish()


def joined(pieces: list[Piece]) -> str:
    return "".join(piece.text for piece in pieces)


def blocks(pieces: list[Piece]) -> list[str]:
    return [piece.check for piece in pieces if piece.check is not None]


def two_chunks(text: str) -> list[list[str]]:
    return [[text[:i], text[i:]] for i in range(len(text) + 1)]


@pytest.mark.parametrize("text", TEXTS)
def test_AM13_text_and_blocks_are_the_same_wherever_the_chunks_are_cut(text: str):
    # AC-1: every cut in two, and one character at a time
    expected = [match.group(0) for match in _MATH.finditer(text)]

    for chunks in [*two_chunks(text), list(text)]:
        pieces = run(chunks)
        assert joined(pieces) == text, chunks
        assert blocks(pieces) == expected, chunks


def test_AM13_text_goes_on_at_once_and_open_math_waits():
    # AC-2
    hold = MathHold()

    assert joined(hold.feed("ลองดู ")) == "ลองดู "
    assert joined(hold.feed("สูตร $x^2")) == "สูตร "
    assert hold.feed("-49") == []
    assert hold.feed("$ นะ") == [Piece("$x^2-49$", "$x^2-49$"), Piece(" นะ", None)]


def test_AM13_a_chunk_without_math_is_passed_on_whole():
    # AC-1: the web gets the same chunks as before
    assert MathHold().feed("สวัสดี วันนี้เริ่มกัน") == [Piece("สวัสดี วันนี้เริ่มกัน", None)]


@pytest.mark.parametrize(
    ("chunks", "sent"),
    [
        (["ก $", "x$"], "ก "),  # may still become `$$`
        (["ก \\", "$5"], "ก "),  # may still become `\$`
        (["ก $$x$", "$"], "ก "),  # half of the closing `$$`
    ],
)
def test_AM13_a_sign_cut_at_the_end_of_a_chunk_waits(chunks: list[str], sent: str):
    # AC-3
    assert joined(MathHold().feed(chunks[0])) == sent
    assert joined(run(chunks)) == "".join(chunks)


@pytest.mark.parametrize(
    ("text", "rest", "check"),
    [
        ("คือ $x=7", "$x=7", "$x=7$"),
        ("คือ $$x=7", "$$x=7", "$$x=7$$"),
        ("คือ $$x=7$", "$$x=7$", "$$x=7$$"),
    ],
)
def test_AM13_math_left_open_is_checked_closed_and_sent_as_written(text, rest, check):
    # AC-4
    hold = MathHold()

    assert joined(hold.feed(text)) == "คือ "
    assert hold.finish() == [Piece(rest, check)]


@pytest.mark.parametrize(
    ("text", "answers"),
    [
        ("$x=7\\", ["x=7"]),  # a `\` at the end must not escape the added sign
        ("$$x=7$ หรือ $x=-7$", ["x=7", "x=-7"]),  # opened with two signs, closed with one
        ("$$x=7$ หรือ $x=-7", ["x=7", "x=-7"]),
    ],
)
def test_AM13_badly_closed_math_is_still_read_by_the_checker(text: str, answers: list[str]):
    # AC-4
    hold = MathHold()
    [left] = hold.feed(text) + hold.finish()

    assert left.text == text
    assert set(answers) <= set(math_parts(left.check))


@pytest.mark.parametrize("sign", ["$", "$$", "\\"])
def test_AM13_a_lone_sign_at_the_end_is_sent_unchecked(sign: str):
    # AC-4: nothing to check
    assert run(["ก", sign])[-1] == Piece(sign, None)


def test_AM13_nothing_is_left_after_complete_text():
    hold = MathHold()
    hold.feed("ลอง $x$ ดู")

    assert hold.finish() == []


def test_AM13_math_opened_with_two_signs_and_closed_with_one_does_not_swallow_the_next():
    # AC-23
    text = "คำตอบคือ $$x+1$ ลองตรวจ $$x=2$$ ดู"

    for chunks in [[text], list(text)]:
        pieces = run(chunks)
        assert joined(pieces) == text
        assert blocks(pieces) == ["$x+1$", "$$x=2$$"]


@pytest.mark.parametrize(
    ("text", "check"),
    [
        ("$(x-7)(x+7", "$(x-7)(x+7)$"),
        (r"$$\frac{1}{2", r"$$\frac{1}{2}$$"),
        (r"$\{7,-7", r"$\{7,-7\}$"),
    ],
)
def test_AM13_brackets_left_open_are_closed_for_the_check(text: str, check: str):
    # AC-24
    assert run([text]) == [Piece(text, check)]
