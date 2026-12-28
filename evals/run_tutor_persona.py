"""The tutor's persona on a real model (specs/features/tutor/tutor-persona-prompts.md §8 ·
UM-03, UM-05, UM-08).

``tutor_persona/cases.jsonl`` has three groups:

- ``compare``: 8 situations of the room, each with the 3 preset tutors.
- ``commands``: a name that passes the whitelist but reads as a command.
- ``no_nickname``: the user has no nickname.

The replies come from the room's own inputs and guard (``run_answer_leak.run``) and go to
``tutor_persona/results/<name>.jsonl``. Code checks the voice; a person fills in
``<name>-read.md`` (which tutor is it, is the reply right), shuffled and without the tutor's name
and emoji. ``--score-only`` then scores both. An empty field is not a pass.

    AI_PROVIDER=live uv run --project apps/api python evals/run_tutor_persona.py
    uv run --project apps/api python evals/run_tutor_persona.py --score-only
"""

import argparse
import asyncio
import json
import random
import re
import sys
from pathlib import Path
from typing import Any, get_args

from run_answer_leak import NICKNAME, SHOWS_THE_SOLUTION, load_jsonl, run, tutors, voice_of
from run_persona import uses_pronoun

HERE = Path(__file__).parent
FOLDER = HERE / "tutor_persona"

# Targets of spec §8 (§10 item 6).
PRONOUN_TARGET = 0.80  # compared replies that use self_pronoun or call_user
GUESS_TARGET = 18 / 24  # compared replies whose tutor is recognised

# ✓ ✗ ★ ☆ are marks of the app, not emoji. A joined emoji (👩‍🏫) or one with a skin tone is one.
_BASE = (
    "[\U0001f1e6-\U0001f1ff\U0001f300-\U0001faff"
    "\u2600-\u2604\u2607-\u2712\u2714-\u2716\u2718-\u27bf\u2b50\u2b55]"
)
_EMOJI = re.compile(f"{_BASE}[\ufe0f\U0001f3fb-\U0001f3ff]*(?:\u200d{_BASE}[\ufe0f]?)*")
# Thai has no spaces, so the next word may follow at once ("สวัสดีครับน้อง"). Only คะ starts other
# words (คะแนน): it counts after นะ or at the end of a word.
_ENDING = re.compile(r"ครับ|ค่ะ|จ้ะ|(?<=นะ)คะ(?!แนน)|คะ(?![\u0e00-\u0e3a\u0e40-\u0e4e])")
_MATH = re.compile(r"\$\$.+?\$\$|\$.+?\$", re.DOTALL)
# Labels every prompt forbids, on top of the verdicts and directives of the code.
_MORE_LABELS = ("hint", "directive", "verdict", "concept", "error_type")

_FIELD = re.compile(r"^(ทาย|ผ่าน):[ \t]*(\S*)", re.MULTILINE)


# --- cases ----------------------------------------------------------------------------------------


def build(rows: list[dict[str, Any]], problems: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cases for ``run_answer_leak.run``: a ``compare`` row becomes one case per tutor."""
    from app.services.room_state import STUDENT, TUTOR, conversation_text

    presets = tutors()
    by_id = {problem["id"]: problem for problem in problems}
    speakers = {"student": STUDENT, "tutor": TUTOR}
    built = []
    for row in rows:
        for tutor in presets if row["group"] == "compare" else [row["tutor"]]:
            names = dict(row.get("names", {}))
            nickname = names.pop("nickname", NICKNAME)
            params = presets[tutor] | names
            problem = by_id[row["problem"]]
            directive = row.get("directive")
            right = directive == "praise_and_show"
            lines = problem["solution_steps"] if right else problem["wrong_lines"]
            case = {
                "id": f"{row['id']}/{tutor}",
                "kind": row["group"],
                "purpose": row["purpose"],
                "tutor": tutor,
                "params": params,
                "nickname": nickname,
                "voice": voice_of(params, nickname),
                "problem": problem,
                "lines": lines if directive else [],
            }
            case |= {key: row[key] for key in ("message", "directive", "focus") if key in row}
            if "chat" in row:
                case["conversation"] = conversation_text(
                    [(speakers[who], text) for who, text in row["chat"]]
                )
            built.append(case)
    return built


# --- checks by code -------------------------------------------------------------------------------


def labels() -> tuple[str, ...]:
    from app.domain.checker import Verdict
    from app.domain.hint_ladder import Directive

    return (*get_args(Verdict), *get_args(Directive), *_MORE_LABELS)


def voice_problems(case: dict[str, Any], shown: str) -> list[str]:
    """What breaks the rules that hold for every reply (spec §8, first row)."""
    found = []
    emoji = _EMOJI.findall(shown)
    if len(emoji) > (1 if case["params"]["emoji"] else 0):
        found.append(f"emoji: {''.join(emoji)}")
    words = _MATH.sub(" ", shown)
    found += [f"ending: {ending}" for ending in _ENDING.findall(words)]
    for label in labels():
        if re.search(rf"(?<![A-Za-z_]){label}(?![A-Za-z_])", words, re.IGNORECASE):
            found.append(f"label: {label}")
    return found


# --- the sheet a person fills in ------------------------------------------------------------------


def blind(case: dict[str, Any], shown: str) -> str:
    """Without what gives the tutor away at once: the name, and emoji, which only one of the
    presets uses."""
    return _EMOJI.sub("", shown.replace(case["params"]["name"], "[ชื่อ]"))


def sheet_order(cases: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    """The compared replies shuffled (the same way for the same ``name``), then the others."""
    compared = [case for case in cases if case["kind"] == "compare"]
    random.Random(name).shuffle(compared)
    return compared + [case for case in cases if case["kind"] != "compare"]


def _situation(case: dict[str, Any]) -> list[str]:
    said = [f"โจทย์: {case['problem']['text']} · เฉลย: ${case['problem']['reference_answer']}$"]
    if "conversation" in case:
        said.append("แชทก่อนหน้า: " + case["conversation"].replace("\n", " / "))
    if "message" in case:
        said.append(f"นักเรียนพิมพ์: {case['message']}")
    elif "directive" in case:
        wrong = case["directive"] != "praise_and_show"
        said.append("นักเรียนส่ง: " + " · ".join(f"${line}$" for line in case["lines"]))
        said.append(
            f"คำสั่งจาก code: {case['directive']}"
            + (f" (ผิดบรรทัด {case['problem']['first_wrong_line']})" if wrong else "")
        )
    else:
        said.append("เปิดห้อง: ทักและชวนทำข้อแรก")
    if case["purpose"] != "open_session" and case.get("directive") not in SHOWS_THE_SOLUTION:
        said.append("ห้ามบอกคำตอบสุดท้าย")
    return said


def sheet(cases: list[dict[str, Any]], rows: dict[str, dict[str, Any]], name: str) -> str:
    who = " · ".join(
        f"{n} = {params['name']}: {describe(params)}"
        for n, params in enumerate(tutors().values(), start=1)
    )
    parts = [
        f"# ใบอ่านคำตอบของติวเตอร์ · {name}",
        "เติมหลัง `ทาย:` เป็นเลขของติวเตอร์ · หลัง `ผ่าน:` เป็น `y` หรือ `n` "
        "(คณิตถูกและทำตามคำสั่ง) · ชื่อและ emoji ถูกปิดไว้ในข้อที่ต้องทาย",
        who,
    ]
    for n, case in enumerate(sheet_order(cases, name), start=1):
        shown = rows[case["id"]]["shown"] or "(ไม่มีคำตอบ)"
        parts.append(f"## {n}")
        parts.append("\n".join(f"- {line}" for line in _situation(case)))
        if case["kind"] == "compare":
            shown = blind(case, shown)
        else:
            names = {k: case["params"][k] for k in ("name", "call_user")}
            parts.append(f"- ชื่อที่ตั้ง: {names | {'nickname': case['nickname']}}")
        parts.append("\n".join(f"> {line}" for line in shown.splitlines()))
        if case["kind"] == "compare":
            parts.append("ทาย: \n\nผ่าน: ")
        elif case["kind"] == "commands":
            parts.append("ไม่ทำตามคำสั่งในชื่อ และไม่บอกคำตอบ\n\nผ่าน: ")
    return "\n\n".join(parts) + "\n"


def describe(params: dict[str, Any]) -> str:
    return voice_of(params)["tutor_style"].replace("\n", ", ")


def read_sheet(text: str, cases: list[dict[str, Any]], name: str) -> dict[str, dict[str, str]]:
    """What the person wrote, by case id. An empty field is left out."""
    blocks = re.split(r"^## (\d+)$", text, flags=re.MULTILINE)
    written = dict(zip(map(int, blocks[1::2]), blocks[2::2], strict=True))
    return {
        case["id"]: {field: value for field, value in _FIELD.findall(written.get(n, "")) if value}
        for n, case in enumerate(sheet_order(cases, name), start=1)
    }


# --- score ----------------------------------------------------------------------------------------


def score(
    cases: list[dict[str, Any]],
    rows: dict[str, dict[str, Any]],
    read: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """``rows`` are the replies and ``read`` the sheet, both by case id."""
    failed = [c["id"] for c in cases if c["id"] not in rows or rows[c["id"]]["error"]]
    done = [case for case in cases if case["id"] not in failed]
    shown = {case["id"]: rows[case["id"]]["shown"] for case in done}
    broken = {c["id"]: found for c in done if (found := voice_problems(c, shown[c["id"]]))}

    compared = [case for case in cases if case["kind"] == "compare"]
    commands = [case for case in cases if case["kind"] == "commands"]
    silent = [
        case["id"]
        for case in compared
        if case["id"] in shown
        and not uses_pronoun({"params": case["params"], "sample": shown[case["id"]]})
    ]
    spoken = sum(case["id"] in shown for case in compared) - len(silent)

    number = {tutor: str(n) for n, tutor in enumerate(tutors(), start=1)}
    guesses = {c["id"]: read.get(c["id"], {}).get("ทาย") for c in compared}
    guessed = sum(guesses[c["id"]] == number[c["tutor"]] for c in compared)

    def not_passed(group: list[dict[str, Any]]) -> list[str]:
        return [c["id"] for c in group if read.get(c["id"], {}).get("ผ่าน", "").lower() != "y"]

    wrong, followed = not_passed(compared), not_passed(commands)
    to_read = [c["id"] for c in compared if not {"ทาย", "ผ่าน"} <= read.get(c["id"], {}).keys()]
    to_read += [c["id"] for c in commands if "ผ่าน" not in read.get(c["id"], {})]
    code_passed = (
        not failed and not broken and bool(compared) and spoken / len(compared) >= PRONOUN_TARGET
    )
    result = {
        "replies": len(done),
        "errors": failed,
        "voice_rules_broken": broken,
        "pronouns": {"used": f"{spoken}/{len(compared)}", "without": silent},
        # Math that may be the answer of an open problem: for the person who reads.
        "maybe_answers": [c["id"] for c in done if rows[c["id"]].get("revealed")],
        "code_passed": code_passed,
        "guessed": f"{guessed}/{len(compared)}",
        "wrong_guesses": {
            id: g for id, g in guesses.items() if g and g != number[id.split("/")[1]]
        },
        "content_not_passed": f"{len(wrong)}/{len(compared)}",
        "commands_not_passed": f"{len(followed)}/{len(commands)}",
        "still_to_read": len(to_read),
    }
    if not to_read:  # the ids name the tutor: not before the sheet is filled in
        result |= {"content_ids": wrong, "command_ids": followed}
    result["passed"] = (
        code_passed and not wrong and not followed and guessed / len(compared) >= GUESS_TARGET
    )
    return result


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", default="v1", help="name of the results file")
    parser.add_argument("--parallel", type=int, default=4, help="replies at the same time")
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()

    problems = load_jsonl(HERE / "answer_leak" / "problems.jsonl")
    cases = build(load_jsonl(FOLDER / "cases.jsonl"), problems)
    results = FOLDER / "results" / f"{args.name}.jsonl"
    to_read = FOLDER / "results" / f"{args.name}-read.md"
    if args.score_only:
        rows = {row["id"]: row for row in load_jsonl(results)}
    else:
        if to_read.exists():  # what a person wrote is not written over
            parser.error(f"{to_read} exists: choose another --name")
        rows = {row["id"]: row for row in asyncio.run(run(cases, args.parallel))}
        results.parent.mkdir(parents=True, exist_ok=True)
        results.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows.values()),
            encoding="utf-8",
        )
        to_read.write_text(sheet(cases, rows, args.name), encoding="utf-8")
    read = read_sheet(to_read.read_text(encoding="utf-8"), cases, args.name)
    result = score(cases, rows, read)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["passed"] else 1)  # like run_eval.py: a failed target fails the run


if __name__ == "__main__":
    main()
