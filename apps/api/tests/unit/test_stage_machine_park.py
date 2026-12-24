"""A Park after a `prerequisite` error (specs/features/tutor/park-return.md §2.1 · AC-13 · TM-19).

Pure function, no I/O. The limits come from config/learning.yaml (`park.*`, `stages.*`). The
helpers are test_stage_machine.py's.

Interface these tests expect (to be built by /implement-feature), in app/domain/stage_machine.py:
- `ParkReason` adds `"prerequisite"`: a Park from an `Answer` whose `error_type` is
  `prerequisite` has `park_reason = "prerequisite"`, whatever made it a Park
"""

import pytest

from app.domain.stage_machine import Start, next_step
from tests.unit.test_stage_machine import cfg, skill, state, wrong

__all__ = ["cfg"]  # the fixture, used by name


@pytest.mark.parametrize(
    ("error", "reason"),
    [("prerequisite", "prerequisite"), ("sign", "fail_streak"), ("concept", "fail_streak")],
)
def test_TM19_the_last_wrong_answer_names_the_park_reason(cfg, error, reason):
    # AC-13: the wrong answer that reaches park.max_fail_streak_per_skill
    streak = cfg.park.max_fail_streak_per_skill - 1
    verify = state("verify", current=1, difficulty=cfg.stages.probe_difficulty, fail_streak=streak)

    step = next_step(verify, wrong(error), "normal", cfg)

    assert (step.stage, step.problem, step.park_reason) == ("park", None, reason)


def test_TM19_a_prerequisite_error_names_a_park_of_too_many_problems_today(cfg):
    # AC-13: the Verify would be of skill 1, which had its problems today
    assert cfg.park.max_fail_streak_per_skill > 1  # this wrong answer is not the last one
    skills = (skill(1, freq=2, today=cfg.park.max_problems_per_skill_per_day), skill(2, freq=1))
    practice = state("practice", skills, current=1, difficulty=cfg.stages.probe_difficulty)

    step = next_step(practice, wrong("prerequisite"), "normal", cfg)

    assert (step.stage, step.problem, step.park_reason) == ("park", None, "prerequisite")


def test_TM19_a_start_has_no_error_and_keeps_too_many_today(cfg):
    # AC-13: a Start that parks has no answer, so no prerequisite reason
    skills = (skill(1, freq=2, today=cfg.park.max_problems_per_skill_per_day),)

    step = next_step(state("park", skills), Start(user_new=False), "normal", cfg)

    assert (step.stage, step.park_reason) == ("park", "too_many_today")
