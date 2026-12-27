"""SymPy service of the answer checker (ai-orchestration.md §2.4.3).

SymPy decides whether each answer line follows from the line before it and whether the final
answer equals the reference; the merge rules (app/domain/checker.py) turn that into a verdict.
The comparison runs in a warm worker process with a timeout from config, because ``simplify``
can hang and starting Python + SymPy takes almost the whole budget. No AI call, no database.
Spec: specs/features/check/sympy-service.md.
"""

import asyncio
import multiprocessing
import queue
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache, partial
from typing import Any

import sympy
from sympy.parsing.latex import parse_latex

from app.domain.checker import AnswerFormat, LineNote, SympyResult
from app.settings import get_settings

# --- results --------------------------------------------------------------------------------

_NOT_PARSED = SympyResult(
    parsed=False, timed_out=False, final_equal=None, final_in_form=None, line_ok=[]
)
_UNDECIDED = SympyResult(
    parsed=True, timed_out=False, final_equal=None, final_in_form=None, line_ok=[]
)
_TIMED_OUT = SympyResult(
    parsed=True, timed_out=True, final_equal=None, final_in_form=None, line_ok=[]
)


class _Unsupported(Exception):
    """A line or the reference cannot be parsed, or is a kind of step we do not check."""


class _Undecided(Exception):
    """SymPy cannot say for sure whether two values are equal."""


# --- parsing (spec §2.1, §2.2) --------------------------------------------------------------

_SPACING = re.compile(r"\\left|\\right|\\[,;:! ]|\$|\s+")
_DEFINITION = re.compile(r"[a-zA-Z](?P<primes>'*)\([a-zA-Z]\)")
_OPEN, _CLOSE = "({[", ")}]"
_EULER = sympy.Symbol("e")
# antlr reads x(x^{2}-1) as a function x applied to x^2 - 1; a single letter that is not part
# of a command (\sin, \ln) and is followed by "(" is a product.
_LETTER_TIMES = re.compile(r"(?<![\\a-zA-Z])([a-zA-Z])\(")
# §2.1 item 7: a function written without brackets, `\cos 3x`. Without its space antlr reads a
# symbol `cosx`; with it, `\cos x \cdot 3` as cos(3x). A `/` after it reads two ways: left alone.
_POWER = r"(?:\^(?:\{[^{}]*\}|\w(?!\d)))?"
_BARE_FUNCTION = re.compile(
    r"(\\(?:arcsin|arccos|arctan|sinh|cosh|tanh|sin|cos|tan|cot|sec|csc|ln|log|exp)(?![a-zA-Z])"
    rf"{_POWER})(?:\s|\\[,;:! ])*(\d*[a-zA-Z]{_POWER})(?![a-zA-Z\d^_])"
    r"(?!\s*(?:/|\\div(?![a-zA-Z])))"
)
# `\ln 2x(x+1)`: also two ways, but `\cos x(2x)` is common, so both are tried (AC-34).
_MAYBE_ARGUMENT = re.compile(r"\s*(?:\(|\\left\s*\(|\\sqrt|\\[dt]?frac)")


@dataclass(frozen=True)
class _Expression:
    """A value, or a chain ``a = b = c`` of values (§10 decision 3)."""

    written: list[sympy.Expr]  # as parsed, for the factored-form check

    @property
    def steps(self) -> list[sympy.Expr]:
        return [step.doit() for step in self.written]

    @property
    def value(self) -> sympy.Expr:
        return self.steps[-1]


@dataclass(frozen=True)
class _Definition:
    """``f(x) = E``, ``f'(x) = E``, ...; ``order`` is the number of primes."""

    order: int
    body: sympy.Expr


@dataclass(frozen=True)
class _Equation:
    """One or more equations separated by commas, e.g. ``x=0, x=\\ln(2)``."""

    sides: list[tuple[sympy.Expr, sympy.Expr]]


_Line = _Expression | _Definition | _Equation


def _split_top_level(text: str, separator: str) -> list[str]:
    """Split on ``separator`` where it is not inside (), {} or []."""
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


def _bracket_functions(latex: str, *, wide: bool = False) -> str:
    """``wide``: a function that may go on after its first letter stays as it was written."""

    def bracket(match: re.Match[str]) -> str:
        if wide and _MAYBE_ARGUMENT.match(latex, match.end()):
            return match[0]
        return f"{match[1]}({match[2]})"

    return _BARE_FUNCTION.sub(bracket, latex)


def _reads_two_ways(latex: str) -> bool:
    return _bracket_functions(latex) != _bracket_functions(latex, wide=True)


def _parse(latex: str, *, wide: bool = False) -> sympy.Expr:
    latex = _bracket_functions(latex, wide=wide)
    # The lark backend silently misreads lines such as 2x\sin(x)+x^{2}\cos(x) (PoC P1).
    try:
        expr = parse_latex(_LETTER_TIMES.sub(r"\1\\cdot(", latex), backend="antlr")
    except Exception as error:  # LaTeXParsingError, or a SymPy error while building the tree
        raise _Unsupported from error
    return expr.xreplace({_EULER: sympy.E})


def _classify(latex: str, answer_format: AnswerFormat, *, wide: bool = False) -> _Line:
    parse = partial(_parse, wide=wide)
    text = _SPACING.sub("", _bracket_functions(latex, wide=wide)).removeprefix("=")
    if not text:
        raise _Unsupported
    parts = [_split_top_level(part, "=") for part in _split_top_level(text, ",")]
    if len(parts) == 1:
        sides = parts[0]
        if len(sides) == 1:
            return _Expression([parse(sides[0])])
        definition = _DEFINITION.fullmatch(sides[0])
        if definition:
            if len(sides) != 2:
                raise _Unsupported
            return _Definition(len(definition["primes"]), parse(sides[1]).doit())
        if answer_format != "equation":
            return _Expression([parse(side) for side in sides])
    if answer_format == "equation" and all(len(sides) == 2 for sides in parts):
        return _Equation([(parse(lhs), parse(rhs)) for lhs, rhs in parts])
    raise _Unsupported


def _symbols(line: _Line) -> set[sympy.Symbol]:
    match line:
        case _Expression():
            exprs = line.written
        case _Definition():
            exprs = [line.body]
        case _Equation():
            exprs = [side for pair in line.sides for side in pair]
    return set().union(*(expr.free_symbols for expr in exprs))


def _variable(lines: list[_Line]) -> sympy.Symbol | None:
    """The one free symbol of the problem (§2.2). Several symbols, as in implicit dy/dx, are
    not supported (§10 decision 2)."""
    symbols = set().union(*(_symbols(line) for line in lines))
    if len(symbols) > 1:
        raise _Unsupported
    return next(iter(symbols), None)


# --- comparing (spec §2.3, §2.4) ------------------------------------------------------------


def _equal(a: sympy.Basic, b: sympy.Basic) -> bool:
    """simplify(a - b) == 0 (§2.4.3), with SymPy's numeric check when simplify is not enough."""
    if a == b:
        return True
    if not (isinstance(a, sympy.Expr) and isinstance(b, sympy.Expr)):
        raise _Undecided
    difference = sympy.simplify(a - b)
    if difference == 0:
        return True
    same = difference.equals(0)
    if same is None:
        if _nonzero_somewhere(difference):
            return False
        raise _Undecided
    return bool(same)


# Positive, non-integer sample points: away from the usual poles (x = 0, ±1, 2) and inside the
# domain of ln and square roots. They prove inequality only; equality still needs simplify.
_SAMPLE_POINTS = (sympy.Rational(3, 7), sympy.Rational(11, 5), sympy.Rational(29, 3))


def _nonzero_somewhere(difference: sympy.Expr) -> bool:
    """A counterexample: at some sample point the difference is a real number that is not 0
    within the evaluation precision (``chop`` drops round-off, so an identity never counts)."""
    symbols = difference.free_symbols
    for point in _SAMPLE_POINTS:
        try:
            value = sympy.N(difference.subs({s: point for s in symbols}), chop=True)
        except Exception:  # pole, unevaluated limit, ...
            continue
        if value.is_real and value.is_finite and value != 0:
            return True
    return False


def _decidable(solutions: sympy.Set) -> sympy.Set:
    """A ConditionSet or ImageSet means SymPy could not solve in closed form."""
    if isinstance(solutions, sympy.Union):
        for part in solutions.args:
            _decidable(part)
    elif not isinstance(solutions, (sympy.FiniteSet, sympy.Interval)) and (
        solutions is not sympy.S.EmptySet
    ):
        raise _Undecided
    return solutions


def _solve(expr: sympy.Expr, variable: sympy.Symbol | None) -> sympy.Set:
    if variable is None:
        raise _Unsupported
    return _decidable(sympy.solveset(expr, variable, sympy.S.Reals))


def _solutions(line: _Equation, variable: sympy.Symbol | None) -> sympy.Set:
    return sympy.Union(*(_solve(lhs - rhs, variable) for lhs, rhs in line.sides))


def _within(a: sympy.Set, b: sympy.Set) -> bool:
    """Every root in ``a`` is in ``b``; False unless both are finite and not empty."""
    if isinstance(a, sympy.FiniteSet) and isinstance(b, sympy.FiniteSet):
        return all(any(_equal(p, q) for q in b) for p in a)
    return False


def _same_set(a: sympy.Set, b: sympy.Set) -> bool:
    return a == b or (_within(a, b) and _within(b, a))


@dataclass(frozen=True)
class _Case:
    """A line with some of the roots of the main line (§2.4.1): ``x=1`` after ``x^{2}=1``."""

    index: int
    roots: sympy.Set
    solved: bool  # written as x = value


@dataclass(frozen=True)
class _Roots:
    """Where an ``equation`` answer stands after a line: the solution set of the main line, and
    the cases written since then."""

    main: sympy.Set
    cases: tuple[_Case, ...] = ()

    @property
    def solved(self) -> sympy.Set:
        return sympy.Union(*(case.roots for case in self.cases if case.solved))

    @property
    def answer(self) -> sympy.Set:
        if not self.cases:
            return self.main
        if any(case.solved for case in self.cases):
            return self.solved
        return sympy.Union(*(case.roots for case in self.cases))


def _is_solved(line: _Equation, variable: sympy.Symbol | None) -> bool:
    return all(
        (lhs == variable and not rhs.free_symbols) or (rhs == variable and not lhs.free_symbols)
        for lhs, rhs in line.sides
    )


def _chain_ok(start: sympy.Expr, steps: list[sympy.Expr]) -> bool:
    previous = [start, *steps[:-1]]
    return all([_equal(step, before) for step, before in zip(steps, previous, strict=True)])


def _line_ok(
    before: _Line | _Roots, line: _Line, *, first: bool, variable: sympy.Symbol | None
) -> bool:
    """Does ``line``, not an equation, follow from ``before``? For line 1, ``before`` is the
    reference (§2.4)."""
    match line:
        case _Expression():
            if isinstance(before, _Expression):
                return _chain_ok(before.value, line.steps)
            if isinstance(before, _Definition):
                return _chain_ok(before.body, line.steps)
        case _Definition():
            if first:
                return True  # restates the problem (§10 decision 1)
            if isinstance(before, _Definition) and line.order > before.order:
                if variable is None:
                    raise _Unsupported
                derivative = sympy.diff(before.body, variable, line.order - before.order)
                return _equal(line.body, derivative)
    raise _Unsupported


def _read_equation(
    before: _Line | _Roots, line: _Equation, *, index: int, variable: sympy.Symbol | None
) -> tuple[bool, _Roots]:
    """An equation keeps the roots of the main line, or is one case of it (§2.4.1)."""
    roots = _solutions(line, variable)
    match before:
        case _Roots():
            pass
        case _Equation():  # the reference
            before = _Roots(_solutions(before, variable))
        case _Definition():  # "set the derivative to 0"
            before = _Roots(_solve(before.body, variable))
        case _:
            raise _Unsupported
    solved = _is_solved(line, variable)
    if _same_set(roots, before.main):
        # An equation still to be solved does not give the roots the cases left out.
        return True, _Roots(roots, () if solved else before.cases)
    if not _within(roots, before.main):
        return False, _Roots(roots)
    cases = before.cases
    if solved and _same_set(before.solved, before.main):
        cases = ()  # every root was written already: this line is the conclusion
    return True, _Roots(before.main, (*cases, _Case(index, roots, solved)))


def _read_line(
    before: _Line | _Roots, line: _Line, *, index: int, variable: sympy.Symbol | None
) -> tuple[bool, _Line | _Roots]:
    """Is ``line`` right after ``before``, and what the next line has to follow from."""
    if isinstance(line, _Equation):
        return _read_equation(before, line, index=index, variable=variable)
    return _line_ok(before, line, first=index == 0, variable=variable), line


def _in_factored_form(written: sympy.Expr, variable: sympy.Symbol | None) -> bool:
    """Every non-constant factor as written cannot be factored further, and carries no
    constant that factor_list would pull out (3x + 6 = 3(x + 2) is not in form)."""

    def factors(expr: sympy.Expr) -> list[sympy.Expr]:
        if isinstance(expr, sympy.Mul):
            return [f for arg in expr.args for f in factors(arg)]
        if isinstance(expr, sympy.Pow) and isinstance(expr.base, sympy.Mul):
            return factors(expr.base)
        return [expr]

    for factor in factors(written):
        if variable is None or not factor.has(variable):
            continue
        base, _ = factor.as_base_exp()
        coefficient, irreducible = sympy.factor_list(base)
        if abs(coefficient) != 1 or len(irreducible) != 1 or irreducible[0][1] != 1:
            return False
    return True


def _parse_answer(
    answer_format: AnswerFormat, reference_answer: str, lines: list[str], *, wide: bool = False
) -> tuple[_Line, list[_Line], sympy.Symbol | None]:
    reference = _classify(reference_answer, answer_format, wide=wide)
    written = [_classify(line, answer_format, wide=wide) for line in lines]
    if isinstance(reference, _Equation) != (answer_format == "equation") or isinstance(
        reference, _Definition
    ):
        raise _Unsupported
    return reference, written, _variable([reference, *written])


@dataclass(frozen=True)
class _Reading:
    line_ok: list[bool]
    line_note: list[LineNote | None]
    befores: list[_Line | _Roots]  # what each line had to follow from
    end: _Line | _Roots


def _read_lines(reference: _Line, written: list[_Line], variable: sympy.Symbol | None) -> _Reading:
    line_ok: list[bool] = []
    line_note: list[LineNote | None] = []
    befores: list[_Line | _Roots] = []
    end: _Line | _Roots = reference
    for index, line in enumerate(written):
        befores.append(end)
        ok, end = _read_line(end, line, index=index, variable=variable)
        is_case = isinstance(end, _Roots) and any(case.index == index for case in end.cases)
        line_ok.append(ok)
        line_note.append("case" if is_case else None)
    if isinstance(end, _Roots) and end.cases:
        wrong = _wrong_case(end, reference, variable, all_ok=all(line_ok))
        if wrong:
            index, note = wrong
            line_ok[index], line_note[index] = False, note
    return _Reading(line_ok, line_note if any(line_note) else [], befores, end)


def _wrong_case(
    end: _Roots, reference: _Line, variable: sympy.Symbol | None, *, all_ok: bool
) -> tuple[int, LineNote] | None:
    """The line to name when an answer ends in cases that are not the right roots (§2.4.1)."""
    first, last = end.cases[0], end.cases[-1]
    if not _same_set(end.answer, end.main):
        # One case all along: the other roots were lost where it was first written.
        one = all(_same_set(case.roots, first.roots) for case in end.cases)
        return (first if one else last).index, "missing_root"
    if all_ok and isinstance(reference, _Equation):
        right = _solutions(reference, variable)
        for case in end.cases:
            if not _within(case.roots, right):
                return case.index, "extra_root"
    return None


def evaluate_lines(
    answer_format: AnswerFormat, reference_answer: str, lines: list[str]
) -> SympyResult:
    """Run the checks of spec §2 in this process. The worker pool calls this function.

    With `\\ln 2x(x+1)` somewhere an answer is right when one of its two readings is, and wrong
    only when both are (§2.1 item 7)."""
    result = _evaluate(answer_format, reference_answer, lines)
    if result.final_equal is None or (result.final_equal and all(result.line_ok)):
        return result
    if not any(map(_reads_two_ways, [reference_answer, *lines])):
        return result
    other = _evaluate(answer_format, reference_answer, lines, wide=True)
    if other.final_equal is None or (other.final_equal and all(other.line_ok)):
        return other
    return result if result.final_equal else other


def _evaluate(
    answer_format: AnswerFormat, reference_answer: str, lines: list[str], *, wide: bool = False
) -> SympyResult:
    if not lines:
        return _NOT_PARSED
    try:
        reference, written, variable = _parse_answer(
            answer_format, reference_answer, lines, wide=wide
        )
        reading = _read_lines(reference, written, variable)

        last, end = written[-1], reading.end
        final_in_form = None
        if answer_format == "equation":
            if not isinstance(end, _Roots):
                raise _Unsupported
            final_equal = _same_set(end.answer, _solutions(reference, variable))
        else:
            if isinstance(last, _Equation):
                raise _Unsupported
            value = last.value if isinstance(last, _Expression) else last.body
            final_equal = _equal(value, reference.value)
            if answer_format == "factored":
                if not isinstance(last, _Expression):
                    raise _Unsupported
                final_in_form = _in_factored_form(last.written[-1], variable)
    except _Unsupported:
        return _NOT_PARSED
    except _Undecided:
        return _UNDECIDED
    except Exception:  # SymPy raises many error types (NotImplementedError, PolynomialError, ...)
        return _UNDECIDED
    return SympyResult(
        parsed=True,
        timed_out=False,
        final_equal=final_equal,
        final_in_form=final_in_form,
        line_ok=reading.line_ok,
        line_note=reading.line_note,
    )


# --- hint for the classifier (check-answer-classifier.md §2.4) ------------------------------


def _sign_flips(expr: sympy.Expr) -> list[sympy.Expr]:
    """``expr`` with the sign of one term of one sum flipped, for every such term, including
    sums inside brackets: (x-2)(x+3) gives (x-2)(x-3) among others."""
    flips = []
    for node in sympy.preorder_traversal(expr):
        if isinstance(node, sympy.Add):
            for term in node.args:
                flipped = sympy.Add(*(-t if t is term else t for t in node.args))
                flips.append(expr.xreplace({node: flipped}))
    return flips


def _flipped_lines(line: _Line) -> list[_Line]:
    match line:
        case _Expression():
            return [
                _Expression([*line.written[:i], flip, *line.written[i + 1 :]])
                for i, step in enumerate(line.written)
                for flip in _sign_flips(step)
            ]
        case _Definition():
            return [_Definition(line.order, flip) for flip in _sign_flips(line.body)]
        case _Equation():
            variants = []
            for i, (lhs, rhs) in enumerate(line.sides):
                for side, flips in ((0, _sign_flips(lhs)), (1, _sign_flips(rhs))):
                    for flip in flips:
                        pair = (flip, rhs) if side == 0 else (lhs, flip)
                        variants.append(_Equation([*line.sides[:i], pair, *line.sides[i + 1 :]]))
            return variants


def _follows(
    before: _Line | _Roots, line: _Line, *, index: int, variable: sympy.Symbol | None
) -> bool:
    try:
        return _read_line(before, line, index=index, variable=variable)[0]
    except Exception:  # undecided, unsupported or a SymPy error: not a hint
        return False


def sign_flip_line(
    answer_format: AnswerFormat, reference_answer: str, lines: list[str]
) -> int | None:
    """Hint ``sign_flip_detected`` (ai-orchestration.md §2.4.4): the first wrong line, if
    flipping one sign makes it follow from the line before. Runs in the worker pool."""
    try:
        reference, written, variable = _parse_answer(answer_format, reference_answer, lines)
        reading = _read_lines(reference, written, variable)
    except Exception:  # not parsed or undecided: SymPy has no wrong line to offer
        return None
    if all(reading.line_ok):
        return None
    i = reading.line_ok.index(False)
    if reading.line_note and reading.line_note[i]:
        return None  # a missing or extra root, not a sign
    for variant in _flipped_lines(written[i]):
        if _follows(reading.befores[i], variant, index=i, variable=variable):
            return i + 1
    return None


# --- worker processes (spec §2.5) -----------------------------------------------------------


class SympyTimeoutError(Exception):
    """The worker did not answer within the timeout; it was stopped and replaced."""


_READY = "ready"


def _worker_main(conn: Any) -> None:
    """Loop of one worker process: run ``(fn, args)`` jobs until the pipe closes."""
    parse_latex("x", backend="antlr")  # load the grammar before saying ready
    conn.send(_READY)
    while True:
        try:
            job = conn.recv()
        except EOFError:
            return
        fn, args = job
        try:
            conn.send((True, fn(*args)))
        except Exception as error:
            conn.send((False, repr(error)))


class _Worker:
    def __init__(self, context: Any) -> None:
        self.conn, child = context.Pipe()
        self.process = context.Process(target=_worker_main, args=(child,), daemon=True)
        self.process.start()
        child.close()
        self.ready = False

    def wait_ready(self) -> None:
        """Starting Python + SymPy takes about 2 s; it does not count towards the timeout."""
        if not self.ready:
            if self.conn.recv() != _READY:
                raise RuntimeError("SymPy worker did not start")
            self.ready = True

    def stop(self) -> None:
        self.process.kill()
        self.process.join()
        self.conn.close()


class SympyWorkerPool:
    """Warm worker processes (``checker.sympy_workers``). A job that runs past its timeout gets
    its worker killed and replaced, so a hanging ``simplify`` never blocks a request."""

    def __init__(self, workers: int) -> None:
        self.workers = workers
        # spawn, not fork: the API process runs threads (asyncio, uvicorn).
        self._context = multiprocessing.get_context("spawn")
        self._idle: queue.Queue[_Worker] = queue.Queue()
        for _ in range(workers):
            self._idle.put(_Worker(self._context))

    async def run(self, fn: Callable[..., Any], *args: Any, timeout_s: float) -> Any:
        return await asyncio.to_thread(self._run, fn, args, timeout_s)

    def _run(self, fn: Callable[..., Any], args: tuple[Any, ...], timeout_s: float) -> Any:
        worker = self._idle.get()
        try:
            worker.wait_ready()
            worker.conn.send((fn, args))
            if not worker.conn.poll(timeout_s):
                worker.stop()
                worker = _Worker(self._context)
                raise SympyTimeoutError
            ok, value = worker.conn.recv()
        except (EOFError, OSError) as error:  # the worker died
            worker.stop()
            worker = _Worker(self._context)
            raise RuntimeError("SymPy worker stopped unexpectedly") from error
        finally:
            self._idle.put(worker)
        if not ok:
            raise RuntimeError(f"SymPy worker failed: {value}")
        return value

    def close(self) -> None:
        while True:
            try:
                self._idle.get_nowait().stop()
            except queue.Empty:
                return


@cache
def default_pool() -> SympyWorkerPool:
    """The pool shared by all requests, sized from config."""
    return SympyWorkerPool(workers=get_settings().learning.checker.sympy_workers)


async def check_lines(
    *,
    answer_format: AnswerFormat,
    reference_answer: str,
    lines: list[str],
    timeout_s: float | None = None,
    pool: SympyWorkerPool | None = None,
) -> SympyResult:
    """SymPy verdict for one answer (spec §3). ``timeout_s`` defaults to
    ``checker.sympy_timeout_seconds``; ``pool`` defaults to the shared pool."""
    if not lines:
        return _NOT_PARSED  # no answer: merge rules decide from the empty lines (§2.6)
    if timeout_s is None:
        timeout_s = get_settings().learning.checker.sympy_timeout_seconds
    pool = pool or default_pool()
    try:
        return await pool.run(
            evaluate_lines, answer_format, reference_answer, lines, timeout_s=timeout_s
        )
    except SympyTimeoutError:
        return _TIMED_OUT


async def detect_sign_flip(
    *,
    answer_format: AnswerFormat,
    reference_answer: str,
    lines: list[str],
    timeout_s: float | None = None,
    pool: SympyWorkerPool | None = None,
) -> int | None:
    """``sign_flip_line`` in the worker pool, with the same timeout as ``check_lines``. The hint
    is optional, so a timeout or a failed worker means no hint, not a failed check
    (check-answer-classifier.md §2.4)."""
    if not lines:
        return None
    if timeout_s is None:
        timeout_s = get_settings().learning.checker.sympy_timeout_seconds
    pool = pool or default_pool()
    try:
        return await pool.run(
            sign_flip_line, answer_format, reference_answer, lines, timeout_s=timeout_s
        )
    except (SympyTimeoutError, RuntimeError):
        return None
