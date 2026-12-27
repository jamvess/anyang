r"""The answer-leak guard of a streamed reply: what the caller gives the gateway, and the part
that holds math back until it can be checked (specs/features/ai/answer-leak-stream.md §2.1,
§2.2 · AM-13).

``MathHold`` is pure. It follows the checker's rule for a math block (``_MATH`` in
app/domain/answer_leak.py), read from a stream: `$…$` or `$$…$$`, and `\$` is a dollar sign.
"""

import re
from dataclasses import dataclass

from app.math.answer_leak import LeakProblem

_OPENING = re.compile(r"(?<!\\)\$\$?")
_CLOSED = re.compile(r"(\$\$|\$(?!\$)).+?(?<!\\)\1", re.DOTALL)
_BRACKET = re.compile(r"\\[{}]|[(){}\[\]]")
_CLOSING = {"(": ")", "[": "]", "{": "}", r"\{": r"\}"}
_LONE_SIGN = re.compile(r"(?<![\\$])\$(?=[^$])")


@dataclass(frozen=True)
class AnswerGuard:
    problem: LeakProblem  # the problem still waiting for an answer; code only, never in a prompt
    allowed: tuple[str, ...]  # texts whose math may be written again (§2.4)
    fallback: str  # sent when no new attempt is left (§2.3 item 3)


@dataclass(frozen=True)
class Piece:
    text: str  # as the model wrote it
    check: str | None  # the closed math block to check before `text` goes on; None outside math


class MathHold:
    """Gives text outside math back at once, and a math block only when it is complete."""

    def __init__(self) -> None:
        self._held = ""

    def feed(self, chunk: str) -> list[Piece]:
        self._held += chunk
        pieces: list[Piece] = []
        while self._held:
            opening = _OPENING.search(self._held)
            if opening is None:
                # A `\` at the end may still become `\$`.
                outside = len(self._held) - self._held.endswith("\\")
            else:
                outside = opening.start()
            if outside:
                pieces.append(Piece(self._take(outside), None))
            if opening is None:
                break
            block = _CLOSED.match(self._held)
            # `$` at the end may still become `$$`: `$$x$` does not match until its last sign.
            if block is None:
                break
            if lone := _closed_with_one(block.group()):
                text = self._take(lone)
                pieces.append(Piece(text, text[1:]))
                continue
            text = self._take(block.end())
            pieces.append(Piece(text, text))
        return pieces

    def finish(self) -> list[Piece]:
        """What is left when the model stops: math it never closed, or a sign on its own."""
        if not self._held:
            return []
        left = self._take(len(self._held))
        return [Piece(left, _closed(left))]

    def _take(self, end: int) -> str:
        taken, self._held = self._held[:end], self._held[end:]
        return taken


def _closed_with_one(block: str) -> int | None:
    r"""`$$x$ … $$`: where the math that opened with two signs and closed with one ends (§2.2
    item 6). Not at the `$` of a `\text{… $x$ …}`, inside braces."""
    lone = _LONE_SIGN.search(block)
    if not block.startswith("$$") or lone is None or _open_brackets(block[: lone.start()]):
        return None
    return lone.end()


def _open_brackets(math: str) -> str:
    """The closing brackets that are missing, innermost first."""
    missing: list[str] = []
    for bracket in _BRACKET.findall(math):
        if bracket in _CLOSING:
            missing.append(_CLOSING[bracket])
        elif missing and missing[-1] == bracket:
            missing.pop()
    return "".join(reversed(missing))


def _closed(left: str) -> str | None:
    r"""Math left open, with the sign that closes it. A `\` at the end would escape that sign."""
    left = left.rstrip("\\")
    if not left.strip("$"):
        return None
    if not left.startswith("$$"):
        return f"{left}{_open_brackets(left)}$"
    if _LONE_SIGN.search(left):  # `$$x$ … $y`: read as `$x$ … $y$`, so each one is checked
        return f"{left[1:]}$"
    if left.endswith("$") and not left.endswith("\\$"):
        return f"{left}$"
    return f"{left}{_open_brackets(left)}$$"
