"""Answer-leak check, step 1: the math of a tutor reply and a string match against the answer
(specs/features/ai/answer-leak-check.md §2.1, §2.2 · AM-13).

Pure functions: no AI call, no SymPy. Step 2 (SymPy, in the worker pool) is
app/math/answer_leak.py.
"""

import re
from collections.abc import Callable, Sequence, Set
from itertools import pairwise

from app.domain.checker import AnswerFormat
from app.domain.room import _plain  # the room's "same LaTeX" rules (room-problems-db.md §2.3)

# `$$…$$` or `$…$`; `\$` is a dollar sign, not math (tutor_reply/v2 output rules).
_MATH = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$|(?<!\\)\$(.+?)(?<!\\)\$", re.DOTALL)
_OPEN, _CLOSE = "({[", ")}]"
# §2.1 item 2: LaTeX spacing is taken out; words and wide spaces separate parts like `,`.
_LATEX_SPACE = re.compile(r"\\[,;:!]")
# Not `\to`: `x \to 0` is not a step.
_SEPARATOR = re.compile(
    r"\\text\{[^{}]*\}|\\\\|(?<!\\);"
    r"|\\(?:q?quad|Rightarrow|implies|Leftrightarrow|iff|therefore|lor|vee|land|wedge|approx)"
    r"(?![A-Za-z])"
)
# How a formula looks, not what it says: `\boxed{…}` (braces two deep), `\begin{aligned}`, `&`.
_IN_BRACES = r"((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)"
_STYLED = re.compile(
    r"\\(?:boxed|fbox|mathbf|mathrm|mathit|boldsymbol|bm|textbf)\s*\{" + _IN_BRACES + r"\}"
)
_LAYOUT = re.compile(
    r"\\(?:begin|end)\{[a-z]+\*?\}(?:\{[lcr|\s]*\})?|\\(?:display|text)style(?![A-Za-z])"
    r"|(?<!\\)&"
)
_MEMBER_OF = re.compile(r"([A-Za-z])\s*\\in\s*\\\{(.*?)\\\}", re.DOTALL)
_SET_BRACE = re.compile(r"\\[{}]")
_END = " \t\r\n.,;"  # a sentence may end inside the dollar signs: `$3.$`
# §2.1 item 3: what step 2 gets besides the LaTeX spacing (spaces stay, `\cos x` is not `\cosx`).
_LEFT_RIGHT = re.compile(r"\\(?:left|right)(?![A-Za-z])")
# §2.1 item 2 (§10 item 6 D): `x = 0`, `x_1 = \pm 7` put a value in; on normalized sides.
_LONE_VARIABLE = re.compile(r"[A-Za-z](?:_[A-Za-z0-9]|_\{[A-Za-z0-9]+\})?")
_LATEX_COMMAND = re.compile(r"\\[A-Za-z]+")
_LETTER = re.compile(r"[A-Za-z]")
# §2.1 item 4 (§10 item 7): a number on its own is the answer only when the words offer it.
_NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")
_BEFORE_NUMBER = re.compile(r"[\s:…]+$")
_OFFER = ("คือ", "ได้", "เป็น", "ตอบ", "เท่ากับ", "ผลลัพธ์", "ลู่เข้าหา", "ลู่เข้าสู่")
_NUMBER_AND = re.compile(r"(?<!\\)\$([^$]+)\$\s*(?:และ|หรือ|กับ|,)$")  # `$7$ และ`, before `$-7$`
_PLUS_MINUS = re.compile(r"\\[pm]m(?![A-Za-z])")


def _split_top_level(text: str, separator: str) -> list[str]:
    """Split on ``separator`` where it is not inside (), {} or [] (as sympy_service does)."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth -= 1
        elif ch == separator and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return parts


def _as_written(side: str) -> str:
    return _LEFT_RIGHT.sub("", side).strip()


def _substitution(sides: Sequence[str]) -> bool:
    """A variable on its own on the left and no letter on the right (normalized sides)."""
    if len(sides) != 2:
        return False
    left, right = sides
    return bool(_LONE_VARIABLE.fullmatch(left)) and not _LETTER.search(
        _LATEX_COMMAND.sub("", right)
    )


def _is_value(side: str) -> bool:
    """A value with no variable: `7`, `\\pm 7`, `\\frac{1}{2}`."""
    return bool(side) and not _LETTER.search(_LATEX_COMMAND.sub("", side))


def _offered(before: str) -> bool:
    """§2.1 item 4: do the words right before a number offer it as the answer? A second number
    (`คือ $7$ และ $-7$`) is offered with the first."""
    words = _BEFORE_NUMBER.sub("", before)
    first = _NUMBER_AND.search(words)
    if first and _is_value(_plain(first.group(1))):
        return _offered(words[: first.start()])
    return not words or words.endswith(_OFFER)


def answer_variable(reference_answer: str, answer_format: AnswerFormat) -> str | None:
    """The `x` of the answer `x=7, x=-7`; None for the other formats."""
    name, equals, _ = reference_answer.partition("=")
    name = _plain(name)
    if answer_format != "equation" or not equals or not _LONE_VARIABLE.fullmatch(name):
        return None
    return name


def _members(match: re.Match[str]) -> str:
    return ",".join(f"{match[1]}={member}" for member in _split_top_level(match[2], ","))


def _steps(math: str) -> str:
    r"""The math without its looks, its steps separated by `,` (§2.1 item 2)."""
    while (plain := _STYLED.sub(r"\1", math)) != math:
        math = plain
    math = _SEPARATOR.sub(",", _LAYOUT.sub("", math))
    # After the row break: `\\,` is a space only when the `\\` before it is not.
    math = _LATEX_SPACE.sub("", math)
    return _SET_BRACE.sub("", _MEMBER_OF.sub(_members, math)).strip(_END)


def _pairs(sides: Sequence[str]) -> list[str]:
    return [f"{a}={b}" for a, b in pairwise(sides) if a and b]


def repeatable(text: str, variable: str | None) -> set[str]:
    """§2.4: the parts of an allowed text that a reply may write again, normalized. A value on
    one side of a pair (`1` in `f(0)=1`) is not one: only the whole pair is."""
    known: set[str] = set()
    for match in _MATH.finditer(text):
        for piece in _split_top_level(_steps(match.group(1) or match.group(2)), ","):
            sides = [side for side in map(_plain, _split_top_level(piece, "=")) if side]
            pairs = _pairs(sides)
            known.update(pairs)
            known.update(side for side in sides if not pairs or not _is_value(side))
            if variable and not pairs:
                known.update(f"{variable}={side}" for side in sides)
    return known


def _parts(
    reply: str,
    form: Callable[[str], str],
    before: str | None,
    variable: str | None,
    known: Set[str],
) -> list[str]:
    parts: list[str] = []
    for match in _MATH.finditer(reply):
        math = match.group(1) or match.group(2)
        block = _steps(math)
        displayed = match.group(1) is not None or r"\boxed" in math
        offered = before is None or displayed or _offered(before + reply[: match.start()])
        if not offered and _NUMBER.fullmatch(_plain(block)):
            continue
        for piece in _split_top_level(block, ","):
            raw = _split_top_level(piece.rstrip(_END), "=")
            pairs = _pairs([_plain(side) for side in raw])
            if pairs and known.issuperset(pairs):
                continue  # written again as it was
            sides = [form(side) for side in raw]
            if variable and offered and len(raw) == 1 and _is_value(_plain(raw[0])):
                # A root without its variable (§2.2); `\\pm 7` is two of them.
                values = [_PLUS_MINUS.sub(sign, sides[0]) for sign in ("+", "-")]
                roots = values if _PLUS_MINUS.search(sides[0]) else sides
                parts.extend(f"{variable}={root.strip().removeprefix('+')}" for root in roots)
            if not _substitution([_plain(side) for side in raw]):
                parts.extend(side for side in sides if side)
            parts.extend(_pairs(sides))
    return [part for part in dict.fromkeys(parts) if _plain(part) not in known]


def math_parts(
    reply: str,
    *,
    before: str | None = None,
    variable: str | None = None,
    known: Set[str] = frozenset(),
) -> list[str]:
    """§2.1: every side of `,` and `=` in every math block (not the sides of a substitution),
    and every `lhs=rhs` pair, normalized with the room's rules; in order, without repeats.

    With ``before``, the text the reader saw before ``reply``, a number on its own is a part only
    when the words offer it (item 4). With ``variable`` an offered value is also `variable=value`.
    ``known`` (``repeatable``) is left out.
    """
    return _parts(reply, _plain, before, variable, known)


def math_parts_as_written(
    reply: str,
    *,
    before: str | None = None,
    variable: str | None = None,
    known: Set[str] = frozenset(),
) -> list[str]:
    r"""The same parts for step 2 (§2.1 item 3): spaces kept, `\left`/`\right` taken out."""
    return _parts(reply, _as_written, before, variable, known)


def text_match(
    parts: Sequence[str], reference_answer: str, answer_format: AnswerFormat
) -> str | None:
    """§2.2 on parts from ``math_parts``: the part that is the answer as written, or None."""
    if answer_format == "equation":  # one root is enough (§10 item 2)
        answers = {_plain(piece) for piece in _split_top_level(reference_answer, ",")}
    else:
        answers = {_plain(reference_answer)}
    return next((part for part in parts if part in answers), None)


def leaking_part_by_text(
    reply: str, reference_answer: str, answer_format: AnswerFormat, before: str = ""
) -> str | None:
    """§2.2: the part of the reply that is the answer as written, or None."""
    variable = answer_variable(reference_answer, answer_format)
    parts = math_parts(reply, before=before, variable=variable)
    return text_match(parts, reference_answer, answer_format)


def leaks_by_text(
    reply: str, reference_answer: str, answer_format: AnswerFormat, before: str = ""
) -> bool:
    return leaking_part_by_text(reply, reference_answer, answer_format, before) is not None
