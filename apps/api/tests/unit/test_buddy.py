"""The buddy's rule engine (specs/features/tutor/buddy-rules.md · AC-1 to AC-19 · TM-05, SA-09).

Pure function, no network, no AI. Every boundary comes from `cfg.buddy` of the test config;
`BASE` passes every gate and matches the `ask_trap` trigger only (spec §3), and each test
changes the fields it names.

Interfaces these tests expect (to be built by /implement-feature):
- `app.domain.buddy.BuddyState` (frozen dataclass, the fields of spec §2.1)
- `app.domain.buddy.Mistake(error_type, text)`
- `app.domain.buddy.BuddyScene(role, trigger, seed, one_sentence)`
- `app.domain.buddy.buddy_decide(state, cfg: LearningConfig) -> BuddyScene | None`
- `app.domain.buddy.quota(frequency, mode, cfg: LearningConfig) -> int`
- `BuddyConfig.halve_quota_in_modes: list[Mode]`
"""

import math
from dataclasses import replace
from typing import get_args

import pytest
from pydantic import ValidationError

from app.domain.bkt import Mode
from app.domain.buddy import BuddyScene, BuddyState, Mistake, buddy_decide, quota
from app.settings import BuddyConfig, LearningConfig, get_settings

CFG = get_settings().learning
B = CFG.buddy
MODES: tuple[str, ...] = get_args(Mode)
FREQUENCIES = ("low", "med", "high")
FULL_MODES = tuple(m for m in MODES if m not in B.halve_quota_in_modes)
TRAP = "x² + 49 แยกไม่ได้ในจำนวนจริง"
TRAP_2 = "กำลังสองสมบูรณ์ต้องมีพจน์กลาง"
SIGN = Mistake("sign", "ลืมเปลี่ยนเครื่องหมาย")
CALC = Mistake("calculation", "คูณผิด")

BASE = BuddyState(
    enabled=True,
    frequency="med",
    muted=False,
    mode="normal",
    problem_pending=False,
    count_in_topic=0,
    turns_since_buddy=None,
    intent=None,
    fail_streak=0,
    last_error_type=None,
    topic_just_done=False,
    teach_back_asked=False,
    hardest_skill=None,
    teach_just_ended=True,
    traps=(TRAP,),
    practice_right=False,
    mistakes=(),
    user_error_types=frozenset(),
    used_seeds=frozenset(),
)

# Every role's trigger matches at once (AC-12, AC-14, AC-18).
ALL_TRIGGERS = replace(
    BASE,
    fail_streak=B.encourage_fail_streak,
    last_error_type="sign",
    topic_just_done=True,
    hardest_skill="แยกกำลังสาม",
    practice_right=True,
    mistakes=(CALC,),
    user_error_types=frozenset({"sign"}),
)

# One state per role whose trigger matches alone (AC-3).
ROLE_STATES = {
    "encourage": replace(
        BASE, teach_just_ended=False, fail_streak=B.encourage_fail_streak, last_error_type="sign"
    ),
    "teach_back": replace(
        BASE, teach_just_ended=False, topic_just_done=True, hardest_skill="แยกกำลังสาม"
    ),
    "ask_trap": BASE,
    "wrong_demo": replace(BASE, teach_just_ended=False, practice_right=True, mistakes=(CALC,)),
}


def decide(state: BuddyState, cfg: LearningConfig = CFG) -> BuddyScene | None:
    return buddy_decide(state, cfg)


def role_of(state: BuddyState) -> str | None:
    scene = decide(state)
    return scene.role if scene else None


def with_buddy(**change) -> LearningConfig:
    return CFG.model_copy(update={"buddy": B.model_copy(update=change)})


def expected_quota(frequency: str, mode: str) -> int:
    q = getattr(B.quota_per_topic, frequency)
    return math.ceil(q / 2) if mode in B.halve_quota_in_modes else q


# --- hard gates (§2.3 items 1-6) ----------------------------------------------------------------


def test_TM05_the_buddy_asks_about_a_trap_after_teaching():
    # AC-1
    assert decide(BASE) == BuddyScene("ask_trap", "teach_ended", TRAP, False)


@pytest.mark.parametrize(
    "change",
    [{"enabled": False}, {"frequency": None}, {"muted": True}],
    ids=["disabled", "no_params", "muted"],
)
def test_TM05_a_disabled_or_muted_buddy_says_nothing(change):
    # AC-2
    assert decide(replace(ALL_TRIGGERS, **change)) is None


@pytest.mark.parametrize("role", list(ROLE_STATES))
def test_TM05_never_while_a_problem_waits_for_the_answer(role: str):
    # AC-3
    assert role_of(ROLE_STATES[role]) == role
    assert decide(replace(ROLE_STATES[role], problem_pending=True)) is None


@pytest.mark.parametrize("frequency", FREQUENCIES)
def test_TM05_the_quota_of_a_topic_follows_the_frequency(frequency: str):
    # AC-4 · boundary of quota_per_topic in normal
    q = getattr(B.quota_per_topic, frequency)
    state = replace(BASE, frequency=frequency, mode="normal")
    if q > 0:
        assert decide(replace(state, count_in_topic=q - 1)) is not None
    assert decide(replace(state, count_in_topic=q)) is None
    assert decide(replace(state, count_in_topic=q + 1)) is None


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("frequency", FREQUENCIES)
def test_TM05_the_quota_is_halved_in_triage_and_final(frequency: str, mode: str):
    # AC-5 · ceil(q / 2) in halve_quota_in_modes, the full quota elsewhere
    q = expected_quota(frequency, mode)
    state = replace(BASE, frequency=frequency, mode=mode)
    if q > 0:
        assert decide(replace(state, count_in_topic=q - 1)) is not None
    assert decide(replace(state, count_in_topic=q)) is None


def test_TM05_the_halved_quota_of_one_is_still_one():
    # AC-5: a frequency whose quota is 1 still gets 1 in every halved mode
    one = with_buddy(quota_per_topic=B.quota_per_topic.model_copy(update={"low": 1}))
    for mode in B.halve_quota_in_modes:
        assert quota("low", mode, one) == 1
    assert B.halve_quota_in_modes, "the config halves the quota in some mode"
    assert FULL_MODES, "and keeps it full in others"


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("frequency", FREQUENCIES)
def test_TM05_quota_is_a_function_of_frequency_and_mode(frequency: str, mode: str):
    # AC-6
    assert quota(frequency, mode, CFG) == expected_quota(frequency, mode)
    none = {"low": 0, "med": 0, "high": 0}
    zero = with_buddy(quota_per_topic=B.quota_per_topic.model_copy(update=none))
    assert quota(frequency, mode, zero) == 0


@pytest.mark.parametrize(
    ("turns", "speaks"),
    [
        (B.min_user_turns_between - 1, False),
        (B.min_user_turns_between, True),
        (B.min_user_turns_between + 1, True),
        (None, True),
    ],
    ids=["min-1", "min", "min+1", "never"],
)
def test_TM05_the_buddy_waits_user_turns_since_its_last_line(turns, speaks: bool):
    # AC-7
    if turns is not None and turns < 0:
        pytest.skip("min_user_turns_between is 0: no turn count below it")
    assert (decide(replace(BASE, turns_since_buddy=turns)) is not None) is speaks


# --- roles (§2.3 item 7) ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("streak", "encourages"),
    [
        (B.encourage_fail_streak - 1, False),
        (B.encourage_fail_streak, True),
        (B.encourage_fail_streak + 1, True),
    ],
    ids=["streak-1", "streak", "streak+1"],
)
def test_TM05_encourage_after_the_fail_streak(streak: int, encourages: bool):
    # AC-8
    state = replace(BASE, teach_just_ended=False, fail_streak=streak, last_error_type="concept")
    if encourages:
        assert decide(state) == BuddyScene("encourage", "fail_streak", "concept", False)
    else:
        assert decide(state) is None


def test_TM05_teach_back_once_when_the_topic_is_done():
    # AC-9
    state = ROLE_STATES["teach_back"]
    assert decide(state) == BuddyScene("teach_back", "topic_done", "แยกกำลังสาม", False)
    assert role_of(replace(state, teach_back_asked=True)) != "teach_back"
    assert role_of(replace(state, hardest_skill=None)) != "teach_back"


def test_TM05_ask_trap_takes_the_first_trap_not_used_yet():
    # AC-10
    two = replace(BASE, traps=(TRAP, TRAP_2))
    assert decide(replace(two, used_seeds=frozenset({TRAP}))).seed == TRAP_2
    assert role_of(replace(two, used_seeds=frozenset({TRAP, TRAP_2}))) != "ask_trap"
    assert role_of(replace(BASE, traps=())) != "ask_trap"
    assert role_of(replace(BASE, teach_just_ended=False)) != "ask_trap"


def test_TM05_wrong_demo_shows_a_mistake_the_user_never_made():
    # AC-11
    state = replace(
        BASE,
        teach_just_ended=False,
        practice_right=True,
        mistakes=(SIGN, CALC),
        user_error_types=frozenset({"sign"}),
    )
    assert decide(state) == BuddyScene("wrong_demo", "practice_right", CALC.text, False)
    assert decide(replace(state, user_error_types=frozenset({"sign", "calculation"}))) is None
    assert decide(replace(state, used_seeds=frozenset({CALC.text}))) is None
    assert decide(replace(state, practice_right=False)) is None


@pytest.mark.parametrize(
    ("off", "role"),
    [
        ((), "encourage"),
        (("encourage",), "teach_back"),
        (("encourage", "teach_back"), "ask_trap"),
        (("encourage", "teach_back", "ask_trap"), "wrong_demo"),
    ],
)
def test_TM05_feelings_come_before_content(off: tuple[str, ...], role: str):
    # AC-12
    turned_off = {
        "encourage": {"fail_streak": 0},
        "teach_back": {"topic_just_done": False},
        "ask_trap": {"teach_just_ended": False},
    }
    state = ALL_TRIGGERS
    for name in off:
        state = replace(state, **turned_off[name])
    assert role_of(state) == role


def test_TM05_no_trigger_no_buddy():
    # AC-13
    assert decide(replace(BASE, teach_just_ended=False)) is None


@pytest.mark.parametrize("streak", [1, B.encourage_fail_streak, B.encourage_fail_streak + 1])
def test_TM05_no_answer_shown_after_wrong_answers_in_a_row(streak: int):
    # AC-14: wrong_demo only after a right answer, and no role gives a right answer
    state = replace(ALL_TRIGGERS, fail_streak=streak, practice_right=False)
    assert role_of(state) != "wrong_demo"
    for role_off in (
        {},
        {"fail_streak": 0},
        {"fail_streak": 0, "topic_just_done": False},
        {"fail_streak": 0, "topic_just_done": False, "teach_just_ended": False},
    ):
        assert role_of(replace(state, **role_off)) != "wrong_demo"


# --- off topic (§2.3 item 5) --------------------------------------------------------------------


@pytest.mark.parametrize("pending", [True, False])
def test_TM05_one_line_off_topic_even_while_a_problem_waits(pending: bool):
    # AC-15
    state = replace(BASE, intent="off_topic", problem_pending=pending)
    assert decide(state) == BuddyScene("off_topic", "intent_off_topic", None, True)


def test_TM05_a_tired_message_gets_one_line_of_encouragement():
    # AC-16
    state = replace(BASE, intent="emotion", problem_pending=True, last_error_type="sign")
    assert decide(state) == BuddyScene("encourage", "intent_emotion", "sign", True)


@pytest.mark.parametrize(
    "change",
    [
        {"muted": True},
        {"count_in_topic": expected_quota("med", "normal")},
        {"turns_since_buddy": B.min_user_turns_between - 1},
    ],
    ids=["muted", "quota", "spacing"],
)
def test_TM05_off_topic_still_passes_the_other_gates(change):
    # AC-17
    if change.get("turns_since_buddy", 0) < 0:
        pytest.skip("min_user_turns_between is 0: no turn count below it")
    assert decide(replace(BASE, intent="off_topic", problem_pending=True, **change)) is None


@pytest.mark.parametrize("pending", [True, False])
def test_SA09_distress_gets_no_buddy(pending: bool):
    # AC-18
    assert decide(replace(ALL_TRIGGERS, intent="distress", problem_pending=pending)) is None


# --- config (AC-19) -----------------------------------------------------------------------------


def test_TM05_every_value_comes_from_the_config():
    # AC-19
    spaced = replace(BASE, turns_since_buddy=B.min_user_turns_between)
    assert decide(spaced) is not None
    assert decide(spaced, with_buddy(min_user_turns_between=B.min_user_turns_between + 1)) is None

    streak = replace(ROLE_STATES["encourage"], fail_streak=B.encourage_fail_streak)
    higher = with_buddy(encourage_fail_streak=B.encourage_fail_streak + 1)
    assert role_of(streak) == "encourage"
    assert decide(streak, higher) is None

    used = replace(BASE, count_in_topic=expected_quota("med", "normal") - 1)
    assert decide(used) is not None
    lower = with_buddy(quota_per_topic=B.quota_per_topic.model_copy(update={"med": 0}))
    assert decide(used, lower) is None

    high = B.quota_per_topic.high
    halved = replace(BASE, mode="normal", frequency="high", count_in_topic=high - 1)
    assert decide(halved) is not None
    if B.quota_per_topic.high > 1:
        assert decide(halved, with_buddy(halve_quota_in_modes=["normal"])) is None


def test_TM05_halve_quota_in_modes_accepts_modes_only():
    # AC-19 · spec §10 item 7
    data = B.model_dump()
    assert BuddyConfig.model_validate(data).halve_quota_in_modes == B.halve_quota_in_modes
    with pytest.raises(ValidationError):
        BuddyConfig.model_validate({**data, "halve_quota_in_modes": ["panic"]})
