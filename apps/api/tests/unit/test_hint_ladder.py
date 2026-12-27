"""The hint ladder as pure rules (specs/features/tutor/demo-room.md §2 K · AC-39, AC-40, AC-48).

Code picks the directive, the LLM only says it (CLAUDE.md rule 1). ``wrong_before`` is how
many wrong answers this problem already had; None means the room has no ladder (not local).
The number of hints comes from ``tutoring.max_hints_before_solution``, read from the config.
"""

import pytest

from app.domain import checker
from app.domain.hint_ladder import attempt_outcome, decide_directive, unfinished
from app.math.sympy_service import evaluate_lines
from app.settings import get_settings


def tutoring(max_hints: int | None = None):
    cfg = get_settings().learning.tutoring
    if max_hints is None:
        return cfg
    return cfg.model_copy(update={"max_hints_before_solution": max_hints})


def directive(
    verdict,
    wrong_before,
    *,
    give_up=False,
    is_unfinished=False,
    no_working=False,
    max_hints=None,
):
    return decide_directive(
        verdict,
        give_up=give_up,
        unfinished=is_unfinished,
        no_working=no_working,
        wrong_before=wrong_before,
        cfg=tutoring(max_hints),
    )


# --- AC-39 · the table of §2 K item 1 (config: max_hints_before_solution = 2) -----------------


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        pytest.param({"verdict": None, "wrong_before": 0, "give_up": True}, "reveal", id="give up"),
        pytest.param(
            {"verdict": None, "wrong_before": 1, "give_up": True},
            "reveal",
            id="give up after a hint",
        ),
        pytest.param(
            {"verdict": "correct", "wrong_before": 0, "is_unfinished": True},
            "continue",
            id="right step, not finished",
        ),
        pytest.param(
            {"verdict": "incomplete", "wrong_before": 1, "is_unfinished": True},
            "continue",
            id="not in the asked form",
        ),
        pytest.param(
            {"verdict": "correct", "wrong_before": 0, "is_unfinished": True, "no_working": True},
            "continue",
            id="unfinished comes before missing working",
        ),
        pytest.param(
            {"verdict": "correct", "wrong_before": 0, "no_working": True},
            "ask_working",
            id="right but no working",
        ),
        pytest.param({"verdict": "correct", "wrong_before": 0}, "praise_and_show", id="correct"),
        pytest.param(
            {"verdict": "correct", "wrong_before": 2},
            "praise_and_show",
            id="correct after two hints",
        ),
        pytest.param({"verdict": "incorrect", "wrong_before": 0}, "hint_1", id="1st wrong"),
        pytest.param({"verdict": "incorrect", "wrong_before": 1}, "hint_2", id="2nd wrong"),
        pytest.param({"verdict": "incorrect", "wrong_before": 2}, "reveal", id="3rd wrong"),
        pytest.param(
            {"verdict": "correct_with_flaw", "wrong_before": 0},
            "reveal",
            id="correct with a flaw",
        ),
    ],
)
def test_AM07_directive_follows_the_ladder(kwargs, expected):
    assert tutoring().max_hints_before_solution == 2, "the table is written for the config value"

    assert directive(**kwargs) == expected


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        pytest.param({"verdict": "correct"}, "praise_and_show", id="correct"),
        pytest.param({"verdict": "correct", "no_working": True}, "ask_working", id="no working"),
        pytest.param({"verdict": "incorrect"}, "reveal", id="1st wrong"),
        pytest.param({"verdict": "incomplete"}, "reveal", id="incomplete"),
        pytest.param(
            {"verdict": "correct", "is_unfinished": True},
            "praise_and_show",
            id="no continue either",
        ),
    ],
)
def test_AM07_no_ladder_outside_local(kwargs, expected):
    # wrong_before None: the room has no ladder, so AM-07 as written today.
    assert directive(wrong_before=None, **kwargs) == expected


# --- AC-40 · unfinished ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("verdict", "last_line", "expected"),
    [
        pytest.param("correct", r"2x\sin(x) + x^{2}\frac{d}{dx}\sin(x)", True, id="d/dx left"),
        pytest.param("correct", r"\frac{d^{2}}{dx^{2}}(x^{4})", True, id="second derivative"),
        pytest.param("correct", r"\frac{d}{d x}(x^{2})", True, id="d/dx with a space"),
        pytest.param("correct", r"\lim_{x \to 2}(x+2)", True, id="lim left"),
        pytest.param("correct", r"\int x\,dx", True, id="integral left"),
        pytest.param("correct", r"\sum_{k=1}^{n} k", True, id="sum left"),
        pytest.param("correct", "d/dx(x^2)", True, id="plain d/dx"),
        pytest.param("correct", r"2x\sin(x)+x^{2}\cos(x)", False, id="finished"),
        pytest.param("incomplete", "(x^2-1)x", True, id="not factored yet"),
        pytest.param("incorrect", r"\frac{d}{dx}x", False, id="wrong is not unfinished"),
        pytest.param("correct_with_flaw", r"\lim_{x \to 2}(x+2)", False, id="flaw is not"),
    ],
)
def test_AM05_unfinished_step(verdict, last_line, expected):
    assert unfinished(verdict, last_line) is expected


# --- AC-48 · boundaries of max_hints_before_solution, and the BKT outcome ---------------------


@pytest.mark.parametrize(
    ("max_hints", "ladder"),
    [
        pytest.param(0, ["reveal"], id="0: the solution at once (AM-07 today)"),
        pytest.param(1, ["hint_1", "reveal"], id="1"),
        pytest.param(3, ["hint_1", "hint_2", "hint_2", "reveal"], id="3: hint_2 again"),
    ],
)
def test_AM07_max_hints_boundary(max_hints, ladder):
    got = [directive("incorrect", n, max_hints=max_hints) for n in range(len(ladder))]

    assert got == ladder


@pytest.mark.parametrize(
    ("chosen", "wrong_before", "max_hints", "expected"),
    [
        pytest.param("praise_and_show", 0, None, (True, True), id="right, no hint"),
        pytest.param("praise_and_show", 1, None, (True, True), id="right after hint_1"),
        pytest.param("praise_and_show", 2, None, (True, False), id="right after hint_2"),
        pytest.param("praise_and_show", 0, 1, (True, True), id="max 1: right, no hint"),
        pytest.param("praise_and_show", 1, 1, (True, False), id="max 1: right after the last hint"),
        pytest.param("reveal", 2, None, (False, True), id="wrong to the end"),
        pytest.param("reveal", 0, None, (False, True), id="gave up"),
        pytest.param("continue", 0, None, None, id="continue: not counted"),
        pytest.param("hint_1", 0, None, None, id="hint: not counted"),
        pytest.param("hint_2", 1, None, None, id="hint 2: not counted"),
        pytest.param("ask_working", 0, None, None, id="no working: not counted"),
    ],
)
def test_PM02_attempt_counted_once_per_problem(chosen, wrong_before, max_hints, expected):
    # §2 K item 8: (is_correct, independent), or None when nothing is recorded yet.
    assert attempt_outcome(chosen, wrong_before, tutoring(max_hints)) == expected


# --- added after the live smoke on Vertex (12 Nov) · not in the reviewed AC-40 table -------------


@pytest.mark.parametrize(
    ("last_line", "expected"),
    [
        pytest.param(r"\lim_{x \to 2}\frac{x+2}{x-1} = 4", False, id="lim worked out to 4"),
        pytest.param(r"\frac{d}{dx}(x^{2}) = 2x", False, id="d/dx worked out"),
        pytest.param(r"x^{2}\sin(x) = \frac{d}{dx}(x^{2})\sin(x)", True, id="d/dx after the ="),
    ],
)
def test_AM05_only_the_part_after_the_last_equals_counts(last_line, expected):
    # The whole line had \lim in it, so a finished limit was taken for an unfinished step.
    assert unfinished("correct", last_line) is expected


# --- added after /code-review (12 Nov) ----------------------------------------------------------


def test_PM02_no_hints_at_all_still_counts_a_right_answer():
    # max 0 is "the solution at once": a right first answer must still count (it was not).
    assert attempt_outcome("praise_and_show", 0, tutoring(0)) == (True, True)


@pytest.mark.parametrize(
    "last_line",
    [
        pytest.param(r"2x\sin(x) + x^{2}\dfrac{d}{dx}\sin(x)", id="dfrac"),
        pytest.param(r"\tfrac{d}{dx}(x^{2})", id="tfrac"),
        pytest.param(r"\frac{\mathrm{d}}{\mathrm{d}x}(x^{2})", id="mathrm d"),
        pytest.param(r"\iint x\,dx\,dy", id="double integral"),
    ],
)
def test_AM05_other_ways_to_write_an_operator(last_line):
    assert unfinished("correct", last_line) is True


# --- equations: working and a value of x (27 Dec · demo-room.md §2 I item 7, K item 2) -----------
#
# Interfaces these tests expect: `working_steps(lines, answer_format=None)` and
# `no_value_given(verdict, lines, *, answer_format, decided_by)` in app/domain/checker.py.


@pytest.mark.parametrize(
    ("lines", "steps"),
    [
        # AC-51: the roots alone are one step, however they are written
        pytest.param(["x=1", "x=-1"], 1, id="two lines"),
        pytest.param(["x=1, x=-1"], 1, id="one line"),
        pytest.param(["x=1", "x=-1", "x=1, x=-1"], 1, id="said twice"),
        pytest.param(["x=1 หรือ x=-1"], 1, id="or in Thai"),
        pytest.param([r"x=1 \text{ or } x=-1"], 1, id="or in LaTeX text"),
        pytest.param([r"x=\pm 1"], 1, id="plus-minus"),
        pytest.param(["x_1=1, x_2=-1"], 1, id="numbered roots"),
        pytest.param(["x=1, -1"], 1, id="name written once"),
        pytest.param(["1=x"], 1, id="the other way round"),
        pytest.param([r"x=0, x=\ln(2)"], 1, id="a value with a function"),
        pytest.param([r"x = -\frac{\sqrt{3}}{2}"], 1, id="a fraction"),
        # AC-52: any other equation is a step
        pytest.param(["3x^{2}-3=0"], 1, id="an equation"),
        pytest.param(["3x^{2}-3=0", "x=1, x=-1"], 2, id="equation, roots"),
        pytest.param(["f'(x)=3x^{2}-3", "x=1", "x=-1"], 2, id="derivative, roots"),
        pytest.param(["x-1=0", "x+1=0"], 2, id="factors"),
        pytest.param(["2x=2", "x=1"], 2, id="2x is not a value"),
        pytest.param(["x=1", " ", ""], 1, id="blank lines"),
    ],
)
def test_AM04_working_steps_of_an_equation(lines, steps):
    assert checker.working_steps(lines, "equation") == steps


@pytest.mark.parametrize("answer_format", [None, "expression", "factored"])
@pytest.mark.parametrize(
    ("lines", "steps"),
    [
        (["(x^2-7^2) = (x-7)(x+7)"], 2),
        (["(x-7)(x+7)"], 1),
        (["x^2-49", "= (x-7)(x+7)"], 2),
        (["a = b = c"], 3),
    ],
)
def test_AM07_working_steps_of_other_formats_stay(lines, steps, answer_format):
    # AC-53
    assert checker.working_steps(lines, answer_format) == steps


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(["3x^{2}-3=0"], True, id="the problem alone"),
        pytest.param(["x-1=0", "x+1=0"], True, id="factors"),
        pytest.param(["3x^{2}-3=0", "(x-1)(x+1)=0"], True, id="one step"),
        pytest.param(["x=1", "x=-1"], False, id="roots"),
        pytest.param(["3x^{2}-3=0", "x=1", "x=-1", "x^{2}=1"], False, id="roots before the end"),
    ],
)
def test_AM05_an_equation_with_no_value_is_not_finished(lines, expected):
    # AC-54
    assert (
        checker.no_value_given("correct", lines, answer_format="equation", decided_by="sympy")
        is expected
    )


@pytest.mark.parametrize(
    ("verdict", "answer_format", "decided_by"),
    [
        pytest.param("incorrect", "equation", "sympy", id="wrong"),
        pytest.param("correct_with_flaw", "equation", "sympy", id="flaw"),
        pytest.param("correct", "equation", "llm", id="the LLM decided"),
        pytest.param("correct", "expression", "sympy", id="another format"),
    ],
)
def test_AM05_no_value_is_only_for_an_equation_sympy_found_right(
    verdict, answer_format, decided_by
):
    # AC-54
    lines = ["x-1=0", "x+1=0"]

    assert (
        checker.no_value_given(verdict, lines, answer_format=answer_format, decided_by=decided_by)
        is False
    )


@pytest.mark.parametrize(
    ("wrong_before", "give_up", "no_working", "expected"),
    [
        pytest.param(0, False, False, "continue", id="ladder"),
        pytest.param(None, False, False, "continue", id="no ladder (staging)"),
        pytest.param(None, False, True, "continue", id="before missing working"),
        pytest.param(None, True, False, "reveal", id="giving up wins"),
    ],
)
def test_AM05_an_equation_with_no_value_goes_on_in_every_room(
    wrong_before, give_up, no_working, expected
):
    # AC-58
    chosen = decide_directive(
        "correct",
        give_up=give_up,
        unfinished=False,
        no_value=True,
        no_working=no_working,
        wrong_before=wrong_before,
        cfg=tutoring(),
    )

    assert chosen == expected


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(r"\theta=\frac{\pi}{2}", id="a Greek name"),
        pytest.param(r"x=\frac{1+\sqrt{5}}{2}", id="a root in a fraction"),
        pytest.param(r"x=1 \\ x=-1", id="a LaTeX line break"),
        pytest.param(r"\therefore x=2e", id="an arrow and e"),
    ],
)
def test_AM05_other_ways_to_give_a_value(line):
    # AC-51, AC-54: a complete answer must never get stuck on "not finished yet".
    assert (
        checker.no_value_given("correct", [line], answer_format="equation", decided_by="sympy")
        is False
    )
    assert checker.working_steps([line], "equation") == 1


@pytest.mark.parametrize("line", [r"2\theta=\pi", r"x=\theta", "x^{2}=4", "x=3-x"])
def test_AM05_a_name_on_both_sides_or_a_coefficient_gives_no_value(line):
    # AC-54
    assert checker.no_value_given("correct", [line], answer_format="equation", decided_by="sympy")


# --- added after /code-review (PR #213) ---------------------------------------------------------


@pytest.mark.parametrize(
    ("reference", "line"),
    [
        ("x=1", r"x\ =\ 1"),
        ("x=1", "(x)=1"),
        ("x=1", r"\left(x\right)=1"),
        ("x=1", "{x}=1"),
        ("x=1", r"x\:=1"),
        ("x=1", r"x=\left(1\right)"),
        (r"\gamma=1", r"\gamma=1"),
        ("x=1, x=-1", r"x=1,\ x=-1"),
        ("x=0, x=\\ln(2)", r"x=0, \ln 2=x"),
        (r"x=\sqrt{3}, x=-\sqrt{3}", r"x=\sqrt{3}, x=-\sqrt{3}"),
    ],
)
def test_AM05_every_answer_sympy_reads_as_solved_gives_a_value(reference, line):
    # A form SymPy accepts and this code cannot read would be "not finished yet" for ever.
    checked = evaluate_lines("equation", reference, [line])
    assert checked.final_equal and all(checked.line_ok)

    assert not checker.no_value_given(
        "correct", [line], answer_format="equation", decided_by="sympy"
    )
    assert checker.working_steps([line], "equation") == 1


@pytest.mark.parametrize(
    ("reference", "lines", "steps"),
    [
        # AC-59: the same root in another form is working
        ("x=7, x=-7", [r"x=\sqrt{49}, x=-\sqrt{49}", "x=7, x=-7"], 2),
        ("x=7, x=-7", [r"x=\pm\sqrt{49}", "x=7, x=-7"], 2),
        ("x=3", [r"x=\frac{6}{2}", "x=3"], 2),
        ("x=2, x=3", [r"x=\frac{5\pm\sqrt{25-24}}{2}", "x=2, x=3"], 2),
        ("x=1, x=-1", [r"x=\pm 1", "x=1, x=-1"], 1),
        ("x=1, x=-1", ["x=1", "x=-1", "x=1, x=-1"], 1),
        (r"x=0, x=\ln(2)", [r"x=\ln 2", "x=0"], 1),
        # AC-60: values of other names are working
        ("x=2, x=3", ["a=1, b=-5, c=6", "x=2, x=3"], 2),
        ("x=2, x=3", ["x_1=2, x_2=3"], 1),
        ("x=2, x=3", ["2, 3"], 1),
    ],
)
def test_AM04_working_written_as_values(reference, lines, steps):
    assert checker.working_steps(lines, "equation", reference) == steps
