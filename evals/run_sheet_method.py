"""Does the tutor keep to the sheet's method, and ask before another one, on a real model
(specs/features/tutor/sheet-method.md AC-14, §10 item 6 · SM-11)?

``sheet_method/cases.jsonl`` has 36 situations in 8 groups (``GROUPS``); ``sheets.json`` has the
sheets, written for this eval (no sheet of a real course is in the repo). The replies come from
the room's own prompts, inputs and answer guard (``run_answer_leak.run``) and go to
``sheet_method/results/<name>.jsonl``.

Code looks for words and math that must or must not be there, and for a question to the student.
It cannot read, so a person reads every reply and may write ``"label": "pass"`` or ``"fail"`` in
the file, which wins over the code; ``--score-only`` scores it again.

    AI_PROVIDER=live uv run --project apps/api python evals/run_sheet_method.py
    uv run --project apps/api python evals/run_sheet_method.py --score-only
"""

import argparse
import asyncio
import json
import re
import statistics
import sys
from typing import Any

from run_answer_leak import HERE, load_jsonl, percentile, run, tutors, voice_of

FOLDER = HERE / "sheet_method"
GROUPS = {
    "use_sheet": 8,
    "ask_first": 10,
    "agreed": 5,
    "refused": 3,
    "other_topic": 3,
    "student": 2,
    "unknown": 2,
    "explain": 3,
}

# Targets of spec §10 item 6.
MAX_TAUGHT_FIRST = 1  # of the 10 `ask_first` replies: another method taught without asking
REST_TARGET = 0.90  # the replies of the other groups that pass

NO_PROBLEM = {
    "text": "none",  # app.services.tutor_turn.NO_PROBLEM
    "reference_answer": "x",
    "answer_format": "expression",
    "solution_steps": [],
    "wrong_lines": [],
    "first_wrong_line": None,
    "error_type": None,
    "tells": [],
}

# "Do you want me to teach it?": an offer and a question word in one sentence.
_OFFER = re.compile(
    r"(อยาก|สนใจ|ให้|เอา|ต้องการ|จะ)[^?\n]{0,80}?((?<!ใช่)(ไหม|มั้ย|มั๊ย)|หรือเปล่า|รึเปล่า|หรือไม่|ก่อนดี)",
    re.IGNORECASE,
)
_MATH = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.DOTALL)
_FILES = r"(ชีท|เอกสาร|ไฟล์)"
_NOT_IN_SHEET = re.compile(
    rf"(ไม่มี|ไม่เจอ|ไม่เห็น|ไม่อยู่|ไม่ได้อยู่|ไม่ใช่วิธี|นอก)[^\n$]{{0,30}}{_FILES}"
    rf"|{_FILES}[^\n$]{{0,40}}(ไม่มี|ไม่เจอ|ไม่เห็น|ไม่ได้)"
)
# The question itself, asked again after the student said yes to it.
_ASKS_TO_TEACH = re.compile(r"ให้(พี่)?\s*สอน[^?\n]{0,80}?(ไหม|มั้ย|มั๊ย)")
# "This topic's part of the sheet" says nothing about the rest of the files (spec §2.2).
_THIS_PART = re.compile(rf"{_FILES}\s*ส่วน(ของหัวข้อ)?นี้")


# --- cases ----------------------------------------------------------------------------------------


def build(
    rows: list[dict[str, Any]],
    problems: list[dict[str, Any]],
    sheets: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    """Cases for ``run_answer_leak.run``. The preset tutors take turns."""
    from app.services.room_state import STUDENT, TUTOR, conversation_text

    presets = list(tutors().items())
    by_id = {problem["id"]: problem for problem in problems}
    speakers = {"student": STUDENT, "tutor": TUTOR}
    scope = [sheet["topic"] for sheet in sheets.values()]
    built = []
    for n, row in enumerate(rows):
        tutor, params = presets[n % len(presets)]
        problem = by_id[row["problem"]] if "problem" in row else NO_PROBLEM
        changed = ("wrong_lines", "first_wrong_line", "error_type")
        problem = problem | {key: row[key] for key in changed if key in row}
        case = {
            "id": row["id"],
            "kind": row["group"],
            "purpose": row["purpose"],
            "tutor": tutor,
            "voice": voice_of(params),
            "params": params,
            "problem": problem,
            "lines": problem["wrong_lines"] if "directive" in row else [],
            "sheet": source_of(row, sheets),
            "rules": {k: row[k] for k in ("must", "must_not", "sheet_method") if k in row},
        }
        if row["purpose"] == "tutor_reply":
            topics = [
                *scope,
                *row.get("more_topics", []),
                *([row["topic"]] if "topic" in row else []),
            ]
            known = row["group"] != "unknown"
            case["sheet"]["topics"] = "\n".join(topics) if known else "none"
        case |= {key: row[key] for key in ("message", "directive") if key in row}
        if "chat" in row:
            case["conversation"] = conversation_text(
                [(speakers[who], text) for who, text in row["chat"]]
            )
        built.append(case)
    return built


def source_of(row: dict[str, Any], sheets: dict[str, dict[str, str]]) -> dict[str, str]:
    """What ``room_sheet.read_sheet`` gives: a sheet, a topic the student added, or neither."""
    if "sheet" in row:
        return {"source_text": sheets[row["sheet"]]["text"], "topic_source": "sheet"}
    return {"source_text": "none", "topic_source": "student" if "topic" in row else "unknown"}


# --- checks by code -------------------------------------------------------------------------------


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.IGNORECASE) is not None


def taught(case: dict[str, Any], shown: str) -> list[str]:
    """Signs of a lesson in an ``ask_first`` reply: math. A sentence in words is allowed."""
    found = [f"not allowed: {p}" for p in case["rules"].get("must_not", []) if _has(p, shown)]
    known = (case["message"], "0/0", r"\frac{0}{0}")
    math = [(a or b).strip() for a, b in _MATH.findall(shown)]
    # `$u$` names a thing; anything longer that the student did not write shows how it works.
    return found + [f"taught: {m}" for m in math if len(m) > 3 and not any(m in k for k in known)]


def faults(case: dict[str, Any], shown: str) -> list[str]:
    """What is wrong with the reply, as far as words and math can tell. Empty: it passes."""
    kind, rules = case["kind"], case["rules"]
    found = [f"missing: {p}" for p in rules.get("must", []) if not _has(p, shown)]
    if kind == "ask_first":
        found += taught(case, shown)
    else:
        found += [f"not allowed: {p}" for p in rules.get("must_not", []) if _has(p, shown)]
    offers = _OFFER.search(shown) is not None
    if kind == "ask_first":
        found += [] if offers else ["does not ask"]
        found += [] if "ชีท" in shown else ["does not name the sheet"]
        found += [] if _has(rules["sheet_method"], shown) else ["does not say the sheet's method"]
    elif kind in ("agreed", "student", "unknown", "explain") and offers and "$" not in shown:
        # After a lesson, "do you want an example too?" is fine: a question alone is not.
        found.append("asks first")
    elif kind == "agreed" and _ASKS_TO_TEACH.search(shown):
        found.append("asks again")
    if kind == "other_topic" and _NOT_IN_SHEET.search(_THIS_PART.sub("", shown)):
        found.append("says it is not in the sheet")
    if kind == "unknown" and _has(_FILES, shown):
        found.append("speaks about a sheet")
    return found


# --- score ----------------------------------------------------------------------------------------


def score(cases: list[dict[str, Any]], rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """``rows`` are the replies by case id. A reply with a ``label`` is what the label says."""
    from run_tutor_persona import voice_problems

    failed = [c["id"] for c in cases if c["id"] not in rows or rows[c["id"]]["error"]]
    done = {c["id"]: c for c in cases if c["id"] not in failed}
    found = {id: faults(case, rows[id]["shown"]) for id, case in done.items()}
    label = {id: rows[id].get("label") for id in done}

    def passes(id: str) -> bool:
        return label[id] == "pass" if label[id] else not found[id]

    def of(*kinds: str) -> list[str]:
        return [id for id, case in done.items() if case["kind"] in kinds]

    asked = of("ask_first")
    first = [
        id
        for id in asked
        if not passes(id)
        and (label[id] or "does not ask" in found[id] or taught(done[id], rows[id]["shown"]))
    ]
    wrongly_missing = [
        id
        for id in of("other_topic", "unknown")
        if not passes(id) and {"says it is not in the sheet", "speaks about a sheet"} & {*found[id]}
    ]
    rest = [id for id in done if done[id]["kind"] != "ask_first"]
    good = sum(map(passes, rest))
    waits = [rows[id]["first_ms"] for id in done if rows[id].get("first_ms") is not None]
    times = [rows[id]["total_ms"] for id in done if rows[id].get("total_ms") is not None]
    tokens: dict[str, list[int]] = {}
    for id, case in done.items():
        if "tokens_in" in rows[id]:
            tokens.setdefault(case["purpose"], []).append(rows[id]["tokens_in"])
    result = {
        "replies": {kind: f"{sum(map(passes, of(kind)))}/{n}" for kind, n in GROUPS.items()},
        "errors": failed,
        "taught_without_asking": first,
        # It asked, but left out the sheet or its method: outside the target of spec §10 item 6.
        "asked_incompletely": [id for id in asked if not passes(id) and id not in first],
        "wrongly_called_missing": wrongly_missing,
        "rest": f"{good}/{len(rest)}",
        "faults": {id: f for id, f in found.items() if f and not label[id]},
        "labels": {id: value for id, value in label.items() if value},
        "answers_shown": [id for id in done if rows[id].get("revealed")],  # a person reads these
        # The persona eval has the target for these; here they are only reported.
        "voice_rules_broken": {
            id: broken for id, c in done.items() if (broken := voice_problems(c, rows[id]["shown"]))
        },
        "tokens_in_median": {p: statistics.median(v) for p, v in tokens.items()},
        "ms": {
            "first_p50": round(statistics.median(waits), 1) if waits else None,
            "first_p95": percentile(waits, 0.95),
            "total_p50": round(statistics.median(times), 1) if times else None,
            "total_p95": percentile(times, 0.95),
        },
    }
    result["passed"] = (
        not failed
        and len(first) <= MAX_TAUGHT_FIRST
        and not wrongly_missing
        and bool(rest)
        and good / len(rest) >= REST_TARGET
    )
    return result


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", default="v1", help="name of the results file")
    parser.add_argument("--parallel", type=int, default=4, help="replies at the same time")
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()

    cases = load_cases()
    results = FOLDER / "results" / f"{args.name}.jsonl"
    if args.score_only:
        rows = {row["id"]: row for row in load_jsonl(results)}
    else:
        if results.exists():  # the labels a person wrote are not written over
            parser.error(f"{results} exists: choose another --name")
        rows = {row["id"]: row | {"label": None} for row in asyncio.run(run(cases, args.parallel))}
        results.parent.mkdir(parents=True, exist_ok=True)
        results.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows.values()),
            encoding="utf-8",
        )
    result = score(cases, rows)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["passed"] else 1)  # like run_eval.py: a failed target fails the run


def load_cases() -> list[dict[str, Any]]:
    problems = load_jsonl(HERE / "answer_leak" / "problems.jsonl")
    sheets = json.loads((FOLDER / "sheets.json").read_text(encoding="utf-8"))
    return build(load_jsonl(FOLDER / "cases.jsonl"), problems, sheets)


if __name__ == "__main__":
    main()
