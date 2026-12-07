"""Migration 0013 of scope edit by chat, read as text (specs/features/scope/scope-edit-chat.md
§2.4, §2.5, §5 · Junior §10 items 2-3 · AC-tenant-apply, AC-owner).

The behaviour runs against Postgres in tests/integration/test_scope_edit_db.py; these checks
keep the two properties that a later edit of the SQL could lose silently: the function runs
with the caller's rights, and the messages table is owner-only.
"""

import re
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[4] / "supabase" / "migrations"


def sql() -> str:
    [path] = MIGRATIONS.glob("0013_*.sql")
    # comments out, so a sentence about "security definer" does not count
    return re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8")).lower()


def test_SA06_apply_scope_edit_runs_as_the_caller() -> None:
    text = sql()
    body = text[text.index("function public.apply_scope_edit") :]
    body = body[: body.index("$$;", body.index("$$") + 2) + 3]
    assert "security invoker" in body
    assert "security definer" not in text


def test_SA06_scope_messages_is_owner_only() -> None:
    text = sql()
    assert "alter table public.scope_messages enable row level security" in text
    policies = re.findall(r"create policy \w+ on public\.scope_messages[^;]*;", text)
    assert policies
    for policy in policies:
        assert "user_id = auth.uid()" in policy
    assert not any(re.search(r"for (update|delete|all)", p) for p in policies)
