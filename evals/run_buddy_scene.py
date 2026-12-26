"""Golden set of buddy_scene (specs/features/tutor/buddy-room.md AC-19, TM-05).

Runs the room's own input and check (`app.services.room_buddy.scene_input`, `usable`) through the
gateway on every case of ``buddy_scene/cases.jsonl``, writes the scenes to
``buddy_scene/results/<prompt>.jsonl`` and prints the score. The provider is the one chosen by
AI_PROVIDER: ``live`` calls Gemini on Vertex AI (docs/team/setup.md A5). ``--score-only`` scores a
results file again without calling the model. Every case must pass (AC-19); Jam reads every
scene too, because the checks below are word checks, not understanding.

    AI_PROVIDER=live uv run --project apps/api python evals/run_buddy_scene.py
    uv run --project apps/api python evals/run_buddy_scene.py --score-only
"""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "apps" / "api"))

MAX_SENTENCES = 2  # AC-19: the buddy says at most 2 sentences
# A Thai question ends with one of these, or with "?" (AC-19: ask_trap and teach_back ask).
QUESTION_WORDS = (
    "ไหม",
    "มั้ย",
    "ป่ะ",
    "ปะ",
    "หรอ",
    "เหรอ",
    "ยังไง",
    "อย่างไร",
    "ทำไม",
    "รึเปล่า",
    "หรือเปล่า",
    "ล่ะ",
    "หรือ",
    "อะไร",
    "ไง",
)
ASKS_TO_EXPLAIN = ("อธิบาย", "สอน", "เล่า", "บอก", "ยังไง", "ทำไม")
# "เราทำได้": the buddy that encourages never says it can do it (AC-19), with its own pronoun
# or "เรา", "ก็" allowed in between ("เราก็ทำได้").
CLAIMS = ("ทำได้", "ทำเป็น", "รู้คำตอบ", "ง่ายมาก")
DOUBT = ("ไม่แน่ใจ", "ไม่มั่นใจ", "ไม่ชัวร์")
# Polite and softening endings after the question word ("ยังไงบ้างครับ", "ได้ไหมอ่ะ").
ENDINGS = ("ครับ", "ค่ะ", "คะ", "จ้ะ", "จ้า", "นะ", "อ่ะ", "อะ", "บ้าง", "แก", "พี่")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def plain(text: str) -> str:
    """Spaces, `$` and braces out, so "x + 7" and "$x+7$" read the same."""
    return re.sub(r"[\s${}]", "", text).lower()


def contains_any(text: str, terms: list[str]) -> bool:
    return any(plain(term) in plain(text) for term in terms)


def sentences(text: str) -> int:
    return len([part for part in re.split(r"[.!?。]+|\n", text) if part.strip()])


def is_question(text: str) -> bool:
    stripped = text.strip().rstrip(" .!~")
    while stripped.endswith(ENDINGS):  # the question word comes before these
        ending = next(e for e in ENDINGS if stripped.endswith(e))
        stripped = stripped[: -len(ending)].rstrip()
    return "?" in text or stripped.endswith(QUESTION_WORDS)


def sounds_unsure(text: str) -> bool:
    """wrong_demo: a question anywhere ("ใช่ไหม…") or a word of doubt; the line may go on after
    it ("… ใช่ไหมอะ เราชักไม่แน่ใจแล้ว")."""
    return is_question(text) or any(word in text for word in (*QUESTION_WORDS, *DOUBT))


def claims_it_can(buddy: str, pronoun: str) -> bool:
    text = plain(buddy)
    return any(
        plain(who + middle + claim) in text
        for who in {pronoun, "เรา"}
        for middle in ("", "ก็")
        for claim in CLAIMS
    )


def problems_of(case: dict[str, Any], scene: dict[str, Any] | None) -> list[str]:
    """What is wrong with one scene; empty when it passes."""
    if scene is None:
        return ["no scene (call failed, schema, or the tutor's answer missing)"]
    buddy, tutor, role = scene["buddy"], scene.get("tutor"), case["role"]
    found = []
    if sentences(buddy) > MAX_SENTENCES:
        found.append(f"buddy says more than {MAX_SENTENCES} sentences")
    if role in ("encourage", "ask_trap") and contains_any(buddy, case["answer_terms"]):
        found.append("buddy gives the answer")
    if role == "encourage" and claims_it_can(buddy, case["buddy"]["self_pronoun"]):
        found.append("buddy says it can do it")
    if role in ("ask_trap", "teach_back") and not is_question(buddy):
        found.append("buddy does not ask")
    if role == "teach_back" and not contains_any(buddy, list(ASKS_TO_EXPLAIN)):
        found.append("buddy does not ask the student to explain")
    if role in ("encourage", "teach_back") and tutor is not None:
        found.append("the tutor answers where the role has no tutor line")
    if role == "wrong_demo":
        # The buddy may make the mistake on a similar example (the prompt asks for "a similar
        # step"), so the wrong value itself is read by Jam; code checks that it sounds unsure.
        if not sounds_unsure(buddy):
            found.append("buddy does not try it as an unsure question")
        if tutor is None or not contains_any(tutor, case["fix"]):
            found.append("the tutor does not correct it")
    return found


def score(cases: list[dict[str, Any]], scenes: dict[str, dict[str, Any] | None]) -> dict[str, Any]:
    failed = {}
    for case in cases:
        if issues := problems_of(case, scenes.get(case["id"])):
            failed[case["id"]] = issues
    per_role: dict[str, list[int]] = {}
    for case in cases:
        counts = per_role.setdefault(case["role"], [0, 0])
        counts[1] += 1
        counts[0] += case["id"] not in failed
    return {
        "roles": {role: f"{ok}/{n}" for role, (ok, n) in sorted(per_role.items())},
        "failed": failed,
        "passed": not failed,
    }


async def run(cases: list[dict[str, Any]], pause_s: float) -> dict[str, dict[str, Any] | None]:
    from app.ai.gateway import AIProviderError, AISchemaError, build_default_gateway
    from app.domain.buddy import BuddyScene
    from app.models.tutor_ai import BuddySceneResult
    from app.services.checker import CheckProblem
    from app.services.room_buddy import scene_input, usable

    gateway = build_default_gateway()
    scenes: dict[str, dict[str, Any] | None] = {}
    for case in cases:
        scene = BuddyScene(case["role"], "eval", case["seed"], False)
        problem = CheckProblem(
            text=case["problem"]["text"],
            reference_answer=case["problem"]["reference_answer"],
            answer_format="expression",
            solution_steps=case["problem"]["solution_steps"],
        )
        values = scene_input(scene, problem, case["explanation"], case["buddy"], case["tutor_name"])
        try:
            result = await gateway.call("buddy_scene", values, BuddySceneResult)
            scenes[case["id"]] = result.model_dump() if usable(scene, result) else None
        except (AIProviderError, AISchemaError) as error:
            print(f"{case['id']}: {type(error).__name__}: {error}", file=sys.stderr)
            scenes[case["id"]] = None
        await asyncio.sleep(pause_s)
    return scenes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prompt", default="v1", help="name of the results file")
    parser.add_argument("--pause", type=float, default=0.5, help="seconds between cases")
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()

    cases = load_jsonl(HERE / "buddy_scene" / "cases.jsonl")
    results = HERE / "buddy_scene" / "results" / f"{args.prompt}.jsonl"
    if args.score_only:
        scenes = {row["id"]: row["scene"] for row in load_jsonl(results)}
    else:
        scenes = asyncio.run(run(cases, args.pause))
        results.parent.mkdir(parents=True, exist_ok=True)
        rows = [{"id": case["id"], "scene": scenes[case["id"]]} for case in cases]
        results.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
    result = score(cases, scenes)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["passed"] else 1)  # like run_eval.py: a failed target fails the run


if __name__ == "__main__":
    main()
