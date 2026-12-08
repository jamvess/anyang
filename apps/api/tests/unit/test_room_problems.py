"""Choosing the topic, its reason, and the card text of a problem
(specs/features/tutor/room-problems-db.md §2.2 items 3-4, §10 item 4 · AC-2, AC-3).

Interfaces these tests expect (to be built by /implement-feature):
- `app.domain.room`: `TopicFacts(id, name, order_index, importance, status, origin)`,
  `choose_topic(topics, mastery, levels, p_init) -> TopicFacts | None` (mastery and levels by
  topic id; a topic missing from them is not started, at `p_init`), `focus_text(topic, level)`,
  `text_latex_of(text)`
"""

import uuid

import pytest

from app.domain.room import TopicFacts, choose_topic, focus_text, text_latex_of
from app.settings import get_settings

P_INIT = get_settings().learning.bkt.p_init


def topic(name: str, stars: int | None, order: int, status: str = "draft") -> TopicFacts:
    return TopicFacts(
        id=uuid.uuid4(), name=name, order_index=order, importance=stars, status=status, origin="doc"
    )


def test_TM01_more_stars_first():
    two, three = topic("แยกตัวประกอบ", 2, 1), topic("ลิมิต", 3, 2)

    assert choose_topic([two, three], {}, {}, P_INIT) == three


def test_TM01_same_stars_lower_mastery_first():
    a, b = topic("ลิมิต", 3, 1), topic("อนุพันธ์", 3, 2)

    assert choose_topic([a, b], {a.id: 0.6, b.id: 0.4}, {}, P_INIT) == b


@pytest.mark.parametrize(
    ("mastery_a", "chosen"),
    [
        pytest.param(P_INIT - 0.01, "a", id="started below p_init beats not started"),
        pytest.param(P_INIT, "a", id="tie on mastery: order_index"),
        pytest.param(P_INIT + 0.01, "b", id="not started (p_init) beats a higher mastery"),
    ],
)
def test_TM01_a_topic_not_started_counts_at_p_init(mastery_a, chosen):
    a, b = topic("ลิมิต", 3, 1), topic("อนุพันธ์", 3, 2)

    got = choose_topic([a, b], {a.id: mastery_a}, {}, P_INIT)

    assert got == {"a": a, "b": b}[chosen]


def test_TM01_zero_stars_and_excluded_are_never_chosen():
    zero = topic("ฟังก์ชัน", 0, 1)
    excluded = topic("ลำดับ", 3, 2, status="excluded")
    one = topic("ปริพันธ์", 1, 3)

    assert choose_topic([zero, excluded, one], {}, {}, P_INIT) == one


def test_TM01_passed_topics_are_skipped_until_all_are_passed():
    a, b = topic("ลิมิต", 3, 1), topic("อนุพันธ์", 2, 2)

    assert choose_topic([a, b], {a.id: 0.97}, {a.id: "passed"}, P_INIT) == b
    every = {a.id: "passed", b.id: "passed"}
    assert choose_topic([a, b], {a.id: 0.97, b.id: 0.96}, every, P_INIT) == b  # lowest mastery


def test_TM01_no_topic_with_a_star_chooses_none():
    assert choose_topic([topic("ฟังก์ชัน", 0, 1), topic("x", None, 2)], {}, {}, P_INIT) is None
    assert choose_topic([], {}, {}, P_INIT) is None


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
