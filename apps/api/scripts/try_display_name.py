"""Try the name the tutor calls the user against a running API: GET /me/profile, PATCH a padded
name, PATCH a name that breaks the rules, then clear it
(specs/features/platform/display-name.md · worklog feat-tutor-calls-by-name step 7).

A dev tool, like try_materials_flow.py. It talks to the API only (no service role), as the browser
would, with the token of an account you type in. Never use the demo account: it must not get a
changed nickname or new tutor sessions (sprint-checklists D2 (ก)). It stops after the first PATCH
so you can open a new tutor room in the browser, and clears the name at the end.

Usage, from apps/api, with the API running (`uv run fastapi dev app/main.py`, AUTH_REQUIRED=true):
    uv run python -m scripts.try_display_name
    uv run python -m scripts.try_display_name --api http://localhost:8000
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from typing import Any

import httpx
from supabase import create_client

from app.models.persona import NICKNAME_RULES
from app.settings import get_settings

PADDED = "  ปาล์ม "
REFUSED = "ปาล์ม!"


def sign_in() -> str:
    env = get_settings().env
    email = input("email (test account, not the demo one): ").strip()
    password = getpass.getpass("password: ")
    client = create_client(env.supabase_url, env.supabase_anon_key.get_secret_value())
    session = client.auth.sign_in_with_password({"email": email, "password": password}).session
    return session.access_token


def show(step: str, response: httpx.Response, expected: int, ok: bool) -> Any:
    body = response.json() if response.content else None
    mark = "OK  " if response.status_code == expected and ok else "FAIL"
    print(f"\n[{mark}] {step} → {response.status_code} (expected {expected})")
    print("  " + json.dumps(body, ensure_ascii=False))
    return body


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    args = parser.parse_args()
    # Thai output in a Windows console (memory: python-utf8-windows-pipe).
    sys.stdout.reconfigure(encoding="utf-8")

    token = sign_in()
    api = httpx.Client(base_url=args.api, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    cap = get_settings().ai.guards.max_persona_text_chars
    message = NICKNAME_RULES.format(max=cap)
    failed = 0

    def patch(step: str, nickname: str | None, expected: int, ok: Any) -> None:
        nonlocal failed
        response = api.patch("/me/profile", json={"nickname": nickname})
        body = response.json() if response.content else None
        good = response.status_code == expected and ok(body)
        failed += not good
        show(step, response, expected, good)

    response = api.get("/me/profile")
    before = show("1 GET /me/profile", response, 200, "x-stub" not in response.headers)
    failed += response.status_code != 200 or "x-stub" in response.headers
    if before and before.get("nickname"):
        print(f"  note: the account had the nickname {before['nickname']!r}; step 4 clears it")

    patch(
        f"2 PATCH nickname {PADDED!r} (trimmed)",
        PADDED,
        200,
        lambda b: b["nickname"] == PADDED.strip(),
    )

    input(
        "\nNow open a NEW tutor room in the browser with this account: the header must say "
        f"{PADDED.strip()} and the greeting must start with 'สวัสดี {PADDED.strip()}!'.\n"
        "Press Enter to go on... "
    )

    patch(
        f"3 PATCH nickname {REFUSED!r} (refused)",
        REFUSED,
        422,
        lambda b: b["error"] == {"code": "validation_error", "message": message},
    )
    patch("4 PATCH nickname null (cleared)", None, 200, lambda b: b["nickname"] is None)

    print(f"\n{'all 4 steps OK' if not failed else f'{failed} step(s) FAILED'}")
    print("A room opened from now on says คุณ and 'สวัสดี!'; earlier greetings stay as they were.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
