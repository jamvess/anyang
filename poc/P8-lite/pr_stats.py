"""P8-lite after the PoC: the same numbers for every PR merged into main since PR #113.

    cd apps/api && uv run python ../../poc/P8-lite/pr_stats.py

For each "Merge pull request #N" commit on main's first-parent line with N >= FIRST_PR:
  - lines added under apps/ by commits whose message has "Co-Authored-By: Claude" (agent)
    and by the other commits (human), the same rule as agent_lines.sh. Merge commits inside
    the branch are skipped. Lockfiles and the generated API schema are not counted.
  - the PR description's self-estimate from .github/pull_request_template.md:
    "% of code written by the agent" and "Number of red → green cycles" (first number).
  - whether a commit named after the self-review (/code-review before merge) changed a counted
    file under apps/. Worklog commits and fixes to documents only do not count.

Needs ``gh`` (logged in) and git history of main. Read only.
Writes poc/P8-lite/results/pr-stats.json.
"""

import json
import re
import statistics
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIRST_PR = 113  # PR of the P8-lite run itself (compute_importance)
SKIPPED_FILES = ("pnpm-lock.yaml", "uv.lock", "package-lock.json", "apps/web/lib/api-schema.ts")
AGENT_TRAILER = re.compile(r"co-authored-by:\s*claude", re.IGNORECASE)
MERGE_SUBJECT = re.compile(r"^Merge pull request #(\d+) ")
PERCENT = re.compile(r"(\d{1,3})\s*%")
CYCLES = re.compile(r"red\s*→\s*green\s+cycles\s*:\s*(\d+)", re.IGNORECASE)


@dataclass
class Pr:
    number: int
    author: str
    merged_at: str
    agent_lines: int
    human_lines: int
    agent_pct_estimate: int | None
    cycles: int | None
    self_review_fix: bool


def agent_pct_estimate(body: str) -> int | None:
    """The first percentage after "Claude Code" on the template line, or None if not given."""
    for line in body.splitlines():
        if "implemented with claude code" in line.lower():
            tail = line[line.lower().index("claude code") + len("claude code") :]
            found = PERCENT.search(tail)
            return int(found.group(1)) if found else None
    return None


def cycles(body: str) -> int | None:
    """The first number after "red → green cycles:", or None if the PR does not say."""
    found = CYCLES.search(body)
    return int(found.group(1)) if found else None


def counted(path: str) -> bool:
    return path.startswith("apps/") and not path.endswith(SKIPPED_FILES)


def is_test(path: str) -> bool:
    return "/tests/" in path or ".test." in path


def from_self_review(subject: str) -> bool:
    """A commit that applies self-review findings, not a worklog note that mentions the review."""
    subject = subject.lower()
    return "self-review" in subject and not subject.startswith("chore(worklog)")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout


def added_lines(numstat: str) -> Counter:
    """Added lines under apps/ in one commit's `--numstat` output, split into code and tests."""
    lines: Counter = Counter()
    for row in numstat.strip().splitlines():
        added, _deleted, path = row.split("\t", 2)
        if added != "-" and counted(path):
            lines["tests" if is_test(path) else "code"] += int(added)
    return lines


def merges() -> list[tuple[int, str]]:
    out = git("log", "--first-parent", "main", "--merges", "--format=%H %s")
    found = []
    for row in out.splitlines():
        sha, subject = row.split(" ", 1)
        m = MERGE_SUBJECT.match(subject)
        if m and int(m.group(1)) >= FIRST_PR:
            found.append((int(m.group(1)), sha))
    return sorted(found)


def branch_numbers(sha: str) -> tuple[Counter, Counter, bool]:
    agent: Counter = Counter()
    human: Counter = Counter()
    fix = False
    # one git call per PR: NUL starts a commit, \x01 ends its message, numstat rows follow
    log = git("log", "--no-merges", "--numstat", "--format=%x00%B%x01", f"{sha}^1..{sha}^2")
    for commit in log.split("\0")[1:]:
        message, numstat = commit.split("\x01", 1)
        lines = added_lines(numstat)
        (agent if AGENT_TRAILER.search(message) else human).update(lines)
        # a counted file is a key of `lines` even when the commit only deletes lines
        fix = fix or (bool(lines) and from_self_review(message.splitlines()[0]))
    return agent, human, fix


def summary(prs: list[Pr], split: dict[str, Counter]) -> dict:
    agent = sum(p.agent_lines for p in prs)
    total = agent + sum(p.human_lines for p in prs)
    # estimates and cycles of document-only PRs are about text, so only PRs with app lines count
    code_prs = [p for p in prs if p.agent_lines + p.human_lines > 0]
    estimates = [p.agent_pct_estimate for p in code_prs if p.agent_pct_estimate is not None]
    with_cycles = [p.cycles for p in code_prs if p.cycles]
    return {
        "prs": len(prs),
        "prs_touching_apps": len(code_prs),
        "lines_agent": agent,
        "lines_total": total,
        "lines_agent_share": round(agent / total, 4) if total else None,
        "lines_by_part": {k: dict(v) for k, v in split.items()},
        "prs_all_lines_by_agent": sum(1 for p in code_prs if p.human_lines == 0),
        "estimate_count": len(estimates),
        "estimate_mean": round(statistics.mean(estimates), 1) if estimates else None,
        "estimate_median": statistics.median(estimates) if estimates else None,
        "prs_with_cycles": len(with_cycles),
        "cycles_total": sum(with_cycles),
        "cycles_median": statistics.median(with_cycles) if with_cycles else None,
        "prs_with_self_review_code_fix": sum(1 for p in prs if p.self_review_fix),
        "by_author": {
            a: sum(1 for p in prs if p.author == a) for a in sorted({p.author for p in prs})
        },
    }


def main() -> int:
    raw = subprocess.run(
        [
            "gh",
            "pr",
            "list",
            "--state",
            "merged",
            "--limit",
            "1000",
            "--json",
            "number,body,author,mergedAt",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    meta = {p["number"]: p for p in json.loads(raw)}
    prs = []
    split = {"agent": Counter(), "human": Counter()}
    for number, sha in merges():
        agent, human, fix = branch_numbers(sha)
        split["agent"].update(agent)
        split["human"].update(human)
        body = meta[number]["body"] or ""
        prs.append(
            Pr(
                number=number,
                author=meta[number]["author"]["login"],
                merged_at=meta[number]["mergedAt"],
                agent_lines=sum(agent.values()),
                human_lines=sum(human.values()),
                agent_pct_estimate=agent_pct_estimate(body),
                cycles=cycles(body),
                self_review_fix=fix,
            )
        )
    result = {
        "first_pr": FIRST_PR,
        "main": git("rev-parse", "--short", "main").strip(),
        "summary": summary(prs, split),
        "prs": [asdict(p) for p in prs],
    }
    out = HERE / "results" / "pr-stats.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(result["summary"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
