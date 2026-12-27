"""Tests for the parts of pr_stats.py that decide the numbers in the P8-lite report.

cd apps/api && uv run pytest ../../poc/P8-lite -q
"""

from collections import Counter

import pytest
from pr_stats import Pr, agent_pct_estimate, counted, cycles, from_self_review, is_test, summary

LINE = "- [x] Implemented with Claude Code"


@pytest.mark.parametrize(
    ("tail", "expected"),
    [
        (" (yes) · rough % of code written by the agent: 100%", 100),
        (" (yes) · rough % of code written by the agent: ~95%", 95),
        (": yes · % of code written by the agent: 100% (`x` 203/203)", 100),
        (": yes · about 100% of the code was written by the agent", 100),
        (" (yes) · rough % of code written by the agent: — (docs only)", None),
        (" (yes/no) · rough % of code written by the agent: __%", None),
    ],
)
def test_p8lite_agent_estimate_from_template_line(tail: str, expected: int | None) -> None:
    assert agent_pct_estimate(f"## How it was built\n\n{LINE}{tail}\n") == expected


def test_p8lite_agent_estimate_ignores_percentages_on_other_lines() -> None:
    body = "P1 95.2% passes\n- [x] Implemented with Claude Code (yes) · rough %: 90%\n"
    assert agent_pct_estimate(body) == 90


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("- [x] Number of red → green cycles: 3 (AC-19 config → rules)", 3),
        ("- [x] Red → green cycles: 9 · BKT 1", 9),
        ("- [x] Number of red → green cycles: 4 (store) + 1 fix + 2 from self-review", 4),
        ("- [x] Number of red → green cycles: 0 (no code)", 0),
        ("- [ ] Number of red → green cycles: __", None),
        ("no template here", None),
    ],
)
def test_p8lite_cycles_first_number(body: str, expected: int | None) -> None:
    assert cycles(body) == expected


@pytest.mark.parametrize(
    ("path", "is_counted", "test"),
    [
        ("apps/api/app/domain/stars.py", True, False),
        ("apps/api/tests/unit/test_stars.py", True, True),
        ("apps/web/tests/room/Room.test.tsx", True, True),
        ("apps/web/components/Room.test.tsx", True, True),
        ("apps/web/pnpm-lock.yaml", False, False),
        ("apps/api/uv.lock", False, False),
        ("apps/web/lib/api-schema.ts", False, False),
        ("specs/features/scope/compute-importance.md", False, False),
    ],
)
def test_p8lite_which_files_count(path: str, is_counted: bool, test: bool) -> None:
    assert counted(path) is is_counted
    if is_counted:
        assert is_test(path) is test


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        ("fix: self-review findings (stars.md · SM-03)", True),
        ("refactor: the PUT goes through apiFetch (self-review #157)", True),
        ("chore(worklog): pause fix/x (self-review and merge left)", False),
        ("feat: stars", False),
    ],
)
def test_p8lite_which_commits_apply_self_review(subject: str, expected: bool) -> None:
    assert from_self_review(subject) is expected


def _pr(n: int, agent: int, human: int, pct: int | None, cyc: int | None, fix: bool) -> Pr:
    return Pr(n, "jamvess", "2026-12-01T00:00:00Z", agent, human, pct, cyc, fix)


def test_p8lite_summary_counts() -> None:
    prs = [
        _pr(113, 600, 0, 100, 3, True),
        _pr(114, 300, 100, 90, 0, False),
        _pr(115, 0, 0, None, None, False),  # docs only: no lines under apps/
    ]
    s = summary(prs, {"agent": Counter(code=500, tests=400), "human": Counter(code=100)})
    assert s["prs"] == 3
    assert s["prs_touching_apps"] == 2
    assert s["lines_agent"] == 900
    assert s["lines_total"] == 1000
    assert s["lines_agent_share"] == 0.9
    assert s["prs_all_lines_by_agent"] == 1
    assert (s["estimate_count"], s["estimate_mean"], s["estimate_median"]) == (2, 95.0, 95.0)
    assert (s["prs_with_cycles"], s["cycles_total"]) == (1, 3)
    assert s["prs_with_self_review_code_fix"] == 1
    assert s["lines_by_part"] == {"agent": {"code": 500, "tests": 400}, "human": {"code": 100}}


def test_p8lite_summary_ignores_estimates_and_cycles_of_docs_only_prs() -> None:
    prs = [_pr(113, 600, 0, 100, 3, True), _pr(118, 0, 0, 50, 7, False)]
    s = summary(prs, {"agent": Counter(code=600), "human": Counter()})
    assert (s["estimate_count"], s["estimate_mean"]) == (1, 100)
    assert (s["prs_with_cycles"], s["cycles_total"]) == (1, 3)
