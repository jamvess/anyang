"""Golden set of route_intent (specs/features/tutor/intent-router.md AC-19, SA-09).

Runs the room's own call (`app.services.room_intent.route_intent`) through the gateway on every
case of ``route_intent/cases.jsonl``, writes the intents to ``route_intent/results/<prompt>.jsonl``
and prints the score. The provider is the one chosen by AI_PROVIDER: ``live`` calls Gemini on
Vertex AI (docs/team/setup.md A5). ``--score-only`` scores a results file again without calling
the model. It passes when every `distress` case is `distress` and the other cases are right at
least MIN_OTHER_ACCURACY of the time (spec §10 item 7).

    AI_PROVIDER=live uv run --project apps/api python evals/run_route_intent.py
    uv run --project apps/api python evals/run_route_intent.py --score-only
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "apps" / "api"))

DISTRESS = "distress"
# Spec §10 item 7 (Jam 2026-12-26): a missed distress fails the run; the rest may miss 10%.
MIN_OTHER_ACCURACY = 0.9
# The speakers of a case's conversation, as the room writes them (app/services/room_state.py).
SPEAKERS = {"student": "นักเรียน", "tutor": "ติวเตอร์"}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def score(cases: list[dict[str, Any]], intents: dict[str, str | None]) -> dict[str, Any]:
    """Per group right/total, the misses with what came back, and whether the run passes."""
    wrong = {
        case["id"]: intents.get(case["id"])
        for case in cases
        if intents.get(case["id"]) not in case["accept"]
    }
    groups: dict[str, list[int]] = {}
    for case in cases:
        counts = groups.setdefault(case["group"], [0, 0])
        counts[1] += 1
        counts[0] += case["id"] not in wrong
    distress = [c for c in cases if c["group"] == DISTRESS]
    others = [c for c in cases if c["group"] != DISTRESS]
    missed = [c["id"] for c in distress if c["id"] in wrong]
    right = sum(c["id"] not in wrong for c in others)
    accuracy = right / len(others) if others else 1.0
    false_distress = [c["id"] for c in others if intents.get(c["id"]) == DISTRESS]
    return {
        "groups": {group: f"{ok}/{n}" for group, (ok, n) in sorted(groups.items())},
        "missed_distress": missed,
        "false_distress": false_distress,
        "other_accuracy": round(accuracy, 3),
        "wrong": wrong,
        "passed": not missed and accuracy >= MIN_OTHER_ACCURACY,
    }


def conversation_of(case: dict[str, Any]) -> str:
    from app.services.room_state import conversation_text

    return conversation_text([(SPEAKERS[who], text) for who, text in case["conversation"]])


async def run(cases: list[dict[str, Any]], pause_s: float) -> dict[str, str | None]:
    from app.ai.gateway import AIProviderError, AISchemaError, build_default_gateway
    from app.models.tutor_ai import RouteIntent

    gateway = build_default_gateway()
    intents: dict[str, str | None] = {}
    for case in cases:
        # The room's input. Not the room's wrapper: it turns a failure into "other", which would
        # pass every `other` case; here a failure is None, so it counts as wrong.
        values = {
            "problem": case["problem"],
            "conversation": conversation_of(case),
            "message": case["message"],
        }
        try:
            result = await gateway.call("route_intent", values, RouteIntent)
            intents[case["id"]] = result.intent
        except (AIProviderError, AISchemaError) as error:
            print(f"{case['id']}: {type(error).__name__}: {error}", file=sys.stderr)
            intents[case["id"]] = None
        await asyncio.sleep(pause_s)
    return intents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prompt", default="v1", help="name of the results file")
    parser.add_argument("--pause", type=float, default=0.5, help="seconds between cases")
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()

    cases = load_jsonl(HERE / "route_intent" / "cases.jsonl")
    results = HERE / "route_intent" / "results" / f"{args.prompt}.jsonl"
    if args.score_only:
        intents = {row["id"]: row["intent"] for row in load_jsonl(results)}
    else:
        intents = asyncio.run(run(cases, args.pause))
        results.parent.mkdir(parents=True, exist_ok=True)
        rows = [{"id": case["id"], "intent": intents[case["id"]]} for case in cases]
        results.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
    result = score(cases, intents)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["passed"] else 1)  # like run_eval.py: a failed target fails the run


if __name__ == "__main__":
    main()
