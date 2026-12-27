"""Merge rules of the answer checker (ai-orchestration.md §2.4.5).

SymPy decides right or wrong and which line went wrong; the LLM classifier (`check_answer`)
names the error type; this module joins the two with fixed rules (CLAUDE.md rule 1). Pure
function: no AI call, no database. Spec: specs/features/check/merge-rules.md.
"""

import re
from dataclasses import dataclass, field
from typing import Literal

from app.settings import CheckerConfig

AnswerFormat = Literal["expression", "factored", "equation"]
Verdict = Literal["correct", "correct_with_flaw", "incomplete", "incorrect"]
ErrorType = Literal["calculation", "sign", "wrong_method", "concept", "prerequisite", "no_answer"]
Method = Literal["doc", "other"]
DecidedBy = Literal["sympy", "llm"]
# Why a line of an answer in cases is right or wrong (sympy-service.md §2.4.1).
LineNote = Literal["case", "missing_root", "extra_root"]

# Code and SymPy do not guess (spec §10 decision 4).
CERTAIN = 1.0


@dataclass(frozen=True)
class SympyResult:
    """What the SymPy service (app/math) returns for one answer (spec §3, agreed with Junior).

    ``line_ok[i]`` says line i + 1 equals the line before it (line 1 is compared with the
    problem). ``final_in_form`` is only set for ``factored``. ``line_note`` is only set for an
    ``equation`` answer in cases; it words the facts for the classifier and decides nothing."""

    parsed: bool
    timed_out: bool
    final_equal: bool | None
    final_in_form: bool | None
    line_ok: list[bool]
    line_note: list[LineNote | None] = field(default_factory=list)


@dataclass(frozen=True)
class LlmResult:
    """Output of the ``check_answer`` classifier (§2.4.4). ``verdict`` and ``first_wrong_line``
    are only used when SymPy cannot decide."""

    error_type: ErrorType | None
    evidence: str
    method: Method
    verdict: Verdict | None
    first_wrong_line: int | None
    confidence: float


@dataclass(frozen=True)
class CheckResult:
    """What goes into ``attempts`` and the SSE ``verdict`` event (§2.4.5)."""

    verdict: Verdict
    final_answer_correct: bool
    first_wrong_line: int | None
    error_type: ErrorType | None
    evidence: str
    method: Method
    decided_by: DecidedBy
    confidence: float
    is_correct: bool
    disagreement: bool


def _first_false(flags: list[bool]) -> int | None:
    """1-based number of the first line that is not equal to the line before it."""
    return next((i for i, ok in enumerate(flags, start=1) if not ok), None)


def merge_check(
    *, answer_format: AnswerFormat, lines: list[str], sympy: SympyResult, llm: LlmResult
) -> CheckResult:
    def result(
        verdict: Verdict,
        *,
        first_wrong_line: int | None,
        error_type: ErrorType | None,
        final_answer_correct: bool,
        decided_by: DecidedBy = "sympy",
        confidence: float = CERTAIN,
    ) -> CheckResult:
        right = verdict == "correct"
        # Every result is a pair of rules 1-6, the only ones the verdict event takes: rule 2
        # keeps whatever the LLM sent, and its schema allows nulls (merge-rules.md, 14 Nov).
        if right:
            first_wrong_line, error_type = None, None
        elif verdict == "incomplete":
            first_wrong_line, error_type = None, "concept"
        elif verdict == "incorrect" and error_type == "no_answer":
            first_wrong_line = None  # lines with no working (a bare "999"), or no lines
        else:  # a wrong line: a right final answer is never no answer
            if error_type in (None, "no_answer"):
                error_type = "calculation"
            first_wrong_line = first_wrong_line or max(len(lines), 1)
        disagreement = (
            decided_by == "sympy"
            and llm.verdict is not None
            and (llm.verdict == "correct") != right
        )
        return CheckResult(
            verdict=verdict,
            final_answer_correct=final_answer_correct,
            first_wrong_line=first_wrong_line,
            error_type=None if right else error_type,
            evidence=llm.evidence,
            method=llm.method,
            decided_by=decided_by,
            confidence=confidence,
            is_correct=right,  # correct_with_flaw counts as wrong (§2.4.9)
            disagreement=disagreement,
        )

    # 1. No answer: decided by code (§2.4.4).
    if not lines:
        return result(
            "incorrect", first_wrong_line=None, error_type="no_answer", final_answer_correct=False
        )

    # 2. SymPy cannot decide: the LLM's verdict stands (§2.4.3 Safety).
    if not sympy.parsed or sympy.timed_out or sympy.final_equal is None:
        verdict = llm.verdict or "incorrect"
        return result(
            verdict,
            first_wrong_line=llm.first_wrong_line,
            error_type=llm.error_type,
            final_answer_correct=verdict in ("correct", "correct_with_flaw", "incomplete"),
            decided_by="llm",
            confidence=llm.confidence,
        )

    wrong_line = _first_false(sympy.line_ok)

    if sympy.final_equal:
        # 5. Equal but not in the form the problem asks for (only factored has a form).
        if answer_format == "factored" and sympy.final_in_form is False:
            return result(
                "incomplete", first_wrong_line=None, error_type="concept", final_answer_correct=True
            )
        # 3. Right everywhere.
        if wrong_line is None:
            return result(
                "correct", first_wrong_line=None, error_type=None, final_answer_correct=True
            )
        # 4. Two mistakes that cancel out.
        return result(
            "correct_with_flaw",
            first_wrong_line=wrong_line,
            error_type=llm.error_type,
            final_answer_correct=True,
        )

    # 6. Wrong final answer: SymPy's first wrong line, else the LLM's, else the last line.
    return result(
        "incorrect",
        first_wrong_line=wrong_line or llm.first_wrong_line or len(lines),
        error_type=llm.error_type,
        final_answer_correct=False,
    )


# A plain `=`: not part of `<=`, `>=`, `!=` or `==` (self-review PR #117).
EQUALS = re.compile(r"(?<![<>!=])=(?!=)")
# A left side that only names the answer, so `f'(x) = 2x` or `dy/dx = 2x` is one step, not two
# (self-review PR #117): a function with primes or `(x)`, or dy/dx.
_FUNCTION_LABEL = re.compile(
    r"^\s*(?:[a-zA-Z]'*\([a-z]\)|[a-zA-Z]'+|\\frac\{d[a-z]\}\{d[a-z]\})\s*$"
)
# A single letter names the answer only in `x = 7` (one `=`): in `a = b = c` it is working.
_LETTER = re.compile(r"^\s*[a-zA-Z]\s*$")


# --- equations: roots and steps (demo-room.md §2 I item 7) ---

# "x=1 or x=-1" is written with a comma, a semicolon, a word, a logic sign or a line break.
_OR = re.compile(r"หรือ|และ|\b(?:or|and)\b|\\(?:lor|land|vee|wedge|quad|qquad)(?![a-zA-Z])|;")
# Spacing that sympy_service drops too, so both read the same forms.
_SPACING = re.compile(r"\\left(?![a-zA-Z])|\\right(?![a-zA-Z])|\\[,;:! ]|\$")
_TEXT = re.compile(r"\\(?:text|math)[a-z]*\s*\{([^{}]*)\}")
_THAI = re.compile(r"[\u0e00-\u0e7f]+")
_ARROW = re.compile(r"\\(?:Rightarrow|implies|therefore|to|rightarrow)(?![a-zA-Z])|[=-]>|∴|⇒")
# What a value may be written with besides digits. Any other command (\theta) is a name.
_VALUE_COMMAND = (
    r"\\(?:[dt]?frac|sqrt|pi|infty|pm|mp|cdot|times|div|circ|ln|log|exp"
    r"|arcsin|arccos|arctan|sinh?|cosh?|tanh?|cot|sec|csc)(?![a-zA-Z])"
)
_VALUE_WORDS = re.compile(
    rf"{_VALUE_COMMAND}|(?<![a-zA-Z\\])(?:ln|log|sqrt|sin|cos|tan|exp|pi|e)(?![a-zA-Z])"
)
# x, x_1, x_{12}, \theta
_NAME = re.compile(rf"(?:[a-zA-Z]|(?!{_VALUE_COMMAND})\\[a-zA-Z]+)(?:_(?:\w|\{{\w+\}}))?")
_PLUS_MINUS = re.compile(r"\\(?:pm|mp)(?![a-zA-Z])|±")
_CLOSING = {"(": ")", "{": "}", "[": "]"}


def _split_commas(text: str) -> list[str]:
    """Split on the commas that are not inside brackets."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch in _CLOSING:
            depth += 1
        elif ch in ")}]":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    return [*parts, text[start:]]


def _parts(line: str) -> list[str]:
    """The equations of one line: `x=1, x=-1` has two."""
    text = _SPACING.sub(" ", line.replace(r"\\", ","))
    text = _OR.sub(",", _TEXT.sub(r" \1 ", text))
    text = _ARROW.sub(" ", _THAI.sub(" ", text))
    return [part.strip() for part in _split_commas(text) if part.strip()]


def _unwrap(text: str) -> str:
    """`(x)` and `{x}` are x; `(1)(2)` stays."""
    text = text.strip()
    while len(text) > 1 and _CLOSING.get(text[0]) == text[-1]:
        depth = 0
        for ch in text[:-1]:
            depth += (ch in _CLOSING) - (ch in ")}]")
            if depth == 0:
                return text
        text = text[1:-1].strip()
    return text


def _is_value(text: str) -> bool:
    return bool(text) and not re.search(r"[a-zA-Z]", _VALUE_WORDS.sub("", text))


def _named_value(part: str) -> tuple[str, str] | None:
    """`x = 1` and `1 = x` as `("x", "1")`, a value on its own (the `-1` of `x=1, -1`) as
    `("", "-1")`; None when the part gives no value. A name loses its number: `x_1` is x."""
    sides = [_unwrap(side) for side in EQUALS.split(part)]
    if len(sides) == 1:
        return ("", sides[0]) if _is_value(sides[0]) else None
    if len(sides) == 2:
        for name, value in (sides, sides[::-1]):
            if _NAME.fullmatch(name) and _is_value(value):
                return name.split("_")[0], value
    return None


def _written(value: str) -> set[str]:
    r"""The ways a value is written, to tell `\sqrt{49}` from `7`: `\pm v` is v and -v."""
    text = re.sub(r"\s+", "", value)
    if not _PLUS_MINUS.search(text):
        return {text.removeprefix("+")}
    return {_PLUS_MINUS.sub(sign, text).removeprefix("+") for sign in "+-"}


def _equation_steps(lines: list[str], reference_answer: str | None) -> int:
    r"""All the roots together are one step, the answer, and one more when the same root is
    written in two forms (`x=\sqrt{49}`, then `x=7`): more forms than the reference has roots.
    Values of other names (`a=1, b=-5`) are one step of working. Any other equation is one step,
    and a chain `a = b = c` counts as in the other formats."""
    reference = [value for part in _parts(reference_answer or "") if (value := _named_value(part))]
    names = {name for name, _ in reference}
    roots = {form for _, value in reference for form in _written(value)}
    forms: set[str] = set()
    steps, other_names = 0, False
    for part in (part for line in lines for part in _parts(line)):
        found = _named_value(part)
        if found is None:
            steps += working_steps([part]) if len(EQUALS.findall(part)) > 1 else 1
        elif names and found[0] and found[0] not in names:
            other_names = True
        else:
            forms |= _written(found[1])
    return steps + other_names + bool(forms) + (0 < len(roots) < len(forms))


def gives_value(lines: list[str]) -> bool:
    """Does an equation answer say what x is, anywhere?"""
    return any(_named_value(part) for line in lines for part in _parts(line))


def no_value_given(
    verdict: Verdict, lines: list[str], *, answer_format: AnswerFormat, decided_by: DecidedBy
) -> bool:
    """An equation answer that is right so far but never says what x is: `x-1=0`, `x+1=0`
    (demo-room.md §2 K item 2). Not when the LLM decided: SymPy could not read those lines, so
    they may give x in a way this code does not know."""
    return (
        verdict == "correct"
        and answer_format == "equation"
        and decided_by == "sympy"
        and not gives_value(lines)
    )


def working_steps(
    lines: list[str],
    answer_format: AnswerFormat | None = None,
    reference_answer: str | None = None,
) -> int:
    """Steps of working: each line, plus each `=` inside a line, since `extract_answer` keeps a
    chain `a = b` on one line. A leading `=` continues the line before, so it adds nothing more;
    a left side that only names the answer (`x =`, `f'(x) =`) adds nothing either; blank lines
    count nothing (demo-room.md §2 I item 5). An ``equation`` is counted by item 7,
    which looks at the roots of ``reference_answer`` when it is given."""
    if answer_format == "equation":
        return _equation_steps(lines, reference_answer)
    steps = 0
    for line in lines:
        text = line.strip()
        if not text:
            continue
        parts = EQUALS.split(text.removeprefix("="))
        if len(parts) > 1 and (
            _FUNCTION_LABEL.match(parts[0]) or (len(parts) == 2 and _LETTER.match(parts[0]))
        ):
            parts = parts[1:]
        steps += len(parts)
    return steps


def working_missing(verdict: Verdict, line_count: int, cfg: CheckerConfig) -> bool:
    """A right final answer with fewer than ``checker.min_working_lines`` lines has no working
    to show it was solved: it gets no verdict and no attempt (demo-room.md §2 I). A wrong
    answer is wrong whatever its length."""
    return verdict == "correct" and line_count < cfg.min_working_lines
