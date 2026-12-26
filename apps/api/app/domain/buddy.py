"""The buddy's rule engine: whether the buddy speaks in this turn and in which role
(specs/features/tutor/buddy-rules.md · ai-orchestration §2.1.3-2.1.5, §2.1.7 · TM-05, SA-09).

Code decides, the LLM speaks: this returns a scene (role + seed) or None, and the prompt writes
the line later. Pure function; every number comes from `cfg.buddy` (config/learning.yaml)."""

import math
from dataclasses import dataclass
from typing import Literal

from app.domain.checker import ErrorType
from app.settings import LearningConfig, Mode

Frequency = Literal["low", "med", "high"]
Intent = Literal["emotion", "off_topic", "distress"]
Role = Literal["encourage", "teach_back", "ask_trap", "wrong_demo", "off_topic"]


@dataclass(frozen=True)
class Mistake:
    """One of `topic_skills.common_mistakes` of the current skill."""

    error_type: ErrorType
    text: str


@dataclass(frozen=True)
class BuddyState:
    """Spec §2.1: what the caller knows at the moment the buddy could speak."""

    enabled: bool
    frequency: Frequency | None
    muted: bool
    mode: Mode
    problem_pending: bool
    count_in_topic: int
    turns_since_buddy: int | None  # None: the buddy has not spoken in this session
    intent: Intent | None
    fail_streak: int
    last_error_type: ErrorType | None
    topic_just_done: bool
    teach_back_asked: bool
    hardest_skill: str | None
    teach_just_ended: bool
    traps: tuple[str, ...]
    practice_right: bool
    mistakes: tuple[Mistake, ...]
    user_error_types: frozenset[ErrorType]
    used_seeds: frozenset[str]


@dataclass(frozen=True)
class BuddyScene:
    """Spec §2.4: the role and what the line is about; `trigger` and `seed` go to
    `buddy_events`. ``one_sentence``: the off-topic exception (§2.3 item 5)."""

    role: Role
    trigger: str
    seed: str | None
    one_sentence: bool


def quota(frequency: Frequency, mode: Mode, cfg: LearningConfig) -> int:
    """Spec §2.2: the persona's quota per topic, halved and rounded up in the halving modes."""
    full: int = getattr(cfg.buddy.quota_per_topic, frequency)
    return math.ceil(full / 2) if mode in cfg.buddy.halve_quota_in_modes else full


def buddy_decide(state: BuddyState, cfg: LearningConfig) -> BuddyScene | None:
    """Spec §2.3: the hard gates, the off-topic exception, then the first role whose trigger
    matches (feelings before content)."""
    if not state.enabled or state.frequency is None or state.muted:
        return None
    if state.intent == "distress":  # SA-09: the distress flow answers, never the buddy
        return None
    if state.count_in_topic >= quota(state.frequency, state.mode, cfg):
        return None
    spacing = cfg.buddy.min_user_turns_between
    if state.turns_since_buddy is not None and state.turns_since_buddy < spacing:
        return None
    if state.intent == "emotion":
        return BuddyScene("encourage", "intent_emotion", state.last_error_type, True)
    if state.intent == "off_topic":
        return BuddyScene("off_topic", "intent_off_topic", None, True)
    if state.problem_pending:  # never while the user is thinking (§2.1.3 item 2)
        return None
    return _role(state, cfg)


def _role(state: BuddyState, cfg: LearningConfig) -> BuddyScene | None:
    """Spec §2.3 item 7, in order; a role without a seed gives way to the next one."""
    if state.fail_streak >= cfg.buddy.encourage_fail_streak:
        return BuddyScene("encourage", "fail_streak", state.last_error_type, False)
    if state.topic_just_done and not state.teach_back_asked and state.hardest_skill:
        return BuddyScene("teach_back", "topic_done", state.hardest_skill, False)
    if state.teach_just_ended:
        trap = next((t for t in state.traps if t not in state.used_seeds), None)
        if trap is not None:
            return BuddyScene("ask_trap", "teach_ended", trap, False)
    if state.practice_right:
        mistake = next(
            (
                m
                for m in state.mistakes
                if m.error_type not in state.user_error_types and m.text not in state.used_seeds
            ),
            None,
        )
        if mistake is not None:
            return BuddyScene("wrong_demo", "practice_right", mistake.text, False)
    return None
