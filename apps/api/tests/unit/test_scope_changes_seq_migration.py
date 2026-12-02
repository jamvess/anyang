"""0018: rows of one scope edit keep their order (specs/features/scope/scope-edit-chat.md §2.8
item 2, §5 · AC-41 · self-review of #188 item 3 · Junior 2026-12-02).

`apply_scope_edit` writes every `scope_changes` row of a message in one statement, so they all get
the same `now()`. `seq` (identity) keeps the order of `p_changes`: the user's rows, then the
`system` rows they caused. The behaviour runs on Postgres in
tests/integration/test_scope_changes_seq_db.py; here is the SQL of 0018 read as text.
"""

import re
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[4] / "supabase" / "migrations"


def sql() -> str:
    [path] = MIGRATIONS.glob("0018_*.sql")
    return re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8")).lower()


def _function(text: str, name: str) -> str:
    body = text[text.index(f"function public.{name}(") :]
    return body[: body.index("$$;", body.index("$$") + 2) + 3]


def test_SM08_scope_changes_gets_seq_and_an_index_on_its_order() -> None:
    text = sql()
    assert re.search(
        r"alter table public\.scope_changes\s+add column seq bigint generated always as identity",
        text,
    )
    assert re.search(r"on public\.scope_changes \(exam_prep_id, created_at, seq\)", text)


def test_SM08_apply_scope_edit_inserts_changes_in_the_order_of_p_changes() -> None:
    body = _function(sql(), "apply_scope_edit")
    assert "with ordinality" in body
    assert re.search(r"insert into public\.scope_changes[^;]*order by", body)


def test_SA06_apply_scope_edit_keeps_its_signature_and_runs_as_the_caller() -> None:
    text = sql()
    body = _function(text, "apply_scope_edit")
    assert "security invoker" in body
    assert "security definer" not in text
    assert "p_expected jsonb default null" in body
    assert "'pt409'" in body  # the conflict guard of 0017 stays
    assert re.search(
        r"grant execute on function public\.apply_scope_edit\(uuid, jsonb, jsonb, jsonb, jsonb\)"
        r" to authenticated",
        text,
    )
