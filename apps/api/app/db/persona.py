"""The user's tutor and buddy personas, read and written with the user's JWT so RLS decides
(specs/features/platform/persona-profile-db.md §2.2-§2.4, §2.7 · apps/api/CLAUDE.md "Database").

A save always adds a row with the next version; old rows stay as they are. The router depends on
the `PersonaRepository` protocol through `get_persona_repository`, so unit tests swap in a fake.
Any failure to reach or use the database becomes `DbUnavailableError` (`503 db_unavailable`).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Protocol

from fastapi import Depends
from supabase import Client

from app.auth import AuthContext, get_auth, get_user_db
from app.db.errors import DbUnavailableError
from app.request_context import get_request_id

log = logging.getLogger(__name__)

_TUTOR = "tutor_profiles"
_BUDDY = "buddy_profiles"


@dataclass(frozen=True)
class PersonaRecord:
    params: Any  # jsonb with no check in the database: the router validates it
    description: str | None
    version: int
    enabled: bool = True  # tutor_profiles has no such column: a tutor is always on


class PersonaRepository(Protocol):
    def tutor(self) -> PersonaRecord | None:
        """The latest tutor persona, or None before the user has chosen one."""
        ...

    def buddy(self) -> PersonaRecord | None:
        """The latest buddy persona, or None before the user has chosen. "No buddy" is a row
        with enabled false."""
        ...

    def save_tutor(self, params: dict[str, Any], description: str | None) -> PersonaRecord:
        """Add the next version and return it."""
        ...

    def save_buddy(
        self, enabled: bool, params: dict[str, Any], description: str | None
    ) -> PersonaRecord:
        """Add the next version and return it. `{}` = saved without params (§2.4 item 2)."""
        ...


def _record(row: dict[str, Any]) -> PersonaRecord:
    return PersonaRecord(
        params=row["params"],
        description=row["description_raw"],
        version=row["version"],
        enabled=row.get("enabled", True),
    )


class SupabasePersonaRepository:
    def __init__(self, client: Client, auth: AuthContext) -> None:
        self._db = client
        self._owner = {"tenant_id": str(auth.tenant_id), "user_id": str(auth.user_id)}

    def _run[T](self, what: str, query: Callable[[], T]) -> T:
        try:
            return query()
        except Exception as error:
            # Not `unavailable()`: a Postgres error can quote the row it refused, and that row
            # holds the user's description (§2.7). `from None` keeps it out of a traceback too.
            log.warning(
                "%s failed (request_id=%s): %s", what, get_request_id(), type(error).__name__
            )
            raise DbUnavailableError(what) from None

    def _latest(self, table: str) -> PersonaRecord | None:
        # Two saves at the same moment can share a version: the newest wins, as in the room
        # (room-sessions-db.md §2 item 5).
        rows = (
            self._db.table(table)
            .select("*")
            .eq("user_id", self._owner["user_id"])
            .order("version", desc=True)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
            .data
        )
        return _record(rows[0]) if rows else None

    def _add(self, table: str, columns: dict[str, Any]) -> PersonaRecord:
        latest = self._latest(table)
        version = latest.version + 1 if latest else 1
        row = {**self._owner, **columns, "version": version}
        return _record(self._db.table(table).insert(row).execute().data[0])

    def tutor(self) -> PersonaRecord | None:
        return self._run("tutor_profiles select", lambda: self._latest(_TUTOR))

    def buddy(self) -> PersonaRecord | None:
        return self._run("buddy_profiles select", lambda: self._latest(_BUDDY))

    def save_tutor(self, params: dict[str, Any], description: str | None) -> PersonaRecord:
        columns = {"params": params, "description_raw": description}
        return self._run("tutor_profiles insert", lambda: self._add(_TUTOR, columns))

    def save_buddy(
        self, enabled: bool, params: dict[str, Any], description: str | None
    ) -> PersonaRecord:
        columns = {"enabled": enabled, "params": params, "description_raw": description}
        return self._run("buddy_profiles insert", lambda: self._add(_BUDDY, columns))


def get_persona_repository(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
) -> PersonaRepository | None:
    """The repository for this user, or None without a user (the router serves the stub)."""
    if auth is None:
        return None
    return SupabasePersonaRepository(get_user_db(auth), auth)
