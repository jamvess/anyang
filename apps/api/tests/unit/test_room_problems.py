"""The reason of the chosen topic and the card text of a problem
(specs/features/tutor/room-problems-db.md §2.2 item 4, §10 item 4 · AC-3).

The tests of `choose_topic` (AC-2) were removed with it: the planner chooses the topic now
(specs/features/planner/planner-room.md · Jam ok 2026-12-21).

Interfaces these tests expect (to be built by /implement-feature):
- `app.domain.room`: `TopicFacts(id, name, order_index, importance, status, origin)`,
  `focus_text(topic, level)`, `text_latex_of(text)`
"""

import uuid

import pytest

from app.domain.room import TopicFacts, focus_text, text_latex_of
from app.settings import get_settings

P_INIT = get_settings().learning.bkt.p_init


def topic(name: str, stars: int | None, order: int, status: str = "draft") -> TopicFacts:
    return TopicFacts(
        id=uuid.uuid4(), name=name, order_index=order, importance=stars, status=status, origin="doc"
    )


def test_TM02_the_reason_is_name_importance_and_level():
    # AC-3
    assert focus_text(topic("ลิมิต", 3, 1), "not_started") == "ลิมิต · ความสำคัญ 3/3 · ยังไม่เริ่ม"
    assert focus_text(topic("อนุพันธ์", 2, 2), "weak") == "อนุพันธ์ · ความสำคัญ 2/3 · อ่อน"


@pytest.mark.parametrize(
    ("text", "latex"),
    [
        (r"หาค่า $\lim_{x \to 2} x^2$", r"\text{หาค่า } \lim_{x \to 2} x^2"),
        (r"แยกตัวประกอบ $x^3-x$ ให้สุด", r"\text{แยกตัวประกอบ } x^3-x \text{ ให้สุด}"),
        ("ข้อนี้ไม่มีสมการ", r"\text{ข้อนี้ไม่มีสมการ}"),
    ],
)
def test_TM13_card_latex_from_the_stored_text(text, latex):
    # §10 item 4: problems has no text_latex column; a reused problem rebuilds it from text.
    assert text_latex_of(text) == latex


# --- added after the live run on Vertex (13 Nov) · spec §2.3 item 4, AC-14 ---------------------


@pytest.mark.parametrize(
    ("expression", "reference", "poses"),
    [
        pytest.param(r"\lim_{x \to 2}\frac{x^{2}-4}{x-2}", "4", True, id="a limit"),
        pytest.param(
            r"\frac{d}{dx}\left(x^{2}\sin(x)\right)",
            r"2x\sin(x)+x^{2}\cos(x)",
            True,
            id="a derivative",
        ),
        pytest.param("x^{3}-x", "x(x-1)(x+1)", True, id="to factor"),
        pytest.param("5 + 1", "6", False, id="arithmetic only"),
        pytest.param("2(2)^{3}-3(2)^{2}-12(2)+5", "-15", False, id="numbers put in already"),
        pytest.param(r"5-\sqrt{7}", r"5-\sqrt{7}", False, id="the answer itself"),
        pytest.param(
            r"\frac{3}{7} \cdot \frac{7}{5}", r"\frac{3}{5}", False, id="commands are not variables"
        ),
    ],
)
def test_AM11_the_expression_must_be_the_problem_not_its_answer(expression, reference, poses):
    from app.domain.room import poses_a_problem

    assert poses_a_problem(expression, reference) is poses


# --- added after /code-review (13 Nov) · not in spec §4 ------------------------------------------


@pytest.mark.parametrize(
    ("text", "latex"),
    [
        pytest.param("ลดลง 20% ภายใน #1", r"\text{ลดลง 20\% ภายใน \#1}", id="percent and hash"),
        pytest.param(r"หาค่า $$x^2$$ นี้", r"\text{หาค่า } x^2 \text{ นี้}", id="display math"),
    ],
)
def test_TM13_card_text_is_escaped_and_display_math_is_math(text, latex):
    assert text_latex_of(text) == latex


@pytest.mark.parametrize(
    ("expression", "poses"),
    [
        pytest.param("x=3, x=2", False, id="solutions in another order"),
        pytest.param(r"x = -\frac{2}{3}", False, id="one solution"),
        pytest.param("x^{2}-5x+6=0", True, id="an equation to solve"),
    ],
)
def test_AM11_solutions_are_the_answer_not_a_problem(expression, poses):
    from app.domain.room import poses_a_problem

    assert poses_a_problem(expression, "x=2, x=3") is poses
