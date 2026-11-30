"""The user's `profiles` row, read and written with the user's JWT so RLS decides
(specs/features/platform/display-name.md §2.2, §2.3 · apps/api/CLAUDE.md "Database").

The router depends on the `ProfileRepository` protocol through `get_profile_repository`, so unit
tests swap in a fake. Any failure to reach or use the database becomes `DbUnavailableError`
(`503 db_unavailable`); details stay in the log. A missing row is None, never created here.
"""

from dataclasses import dataclass
from typing import Annotated, Any, Protocol

from fastapi import Depends
from supabase import Client

from app.auth import AuthContext, get_auth, get_user_db
from app.db.errors import unavailable

_COLUMNS = "nickname,education_level,explain_language"


@dataclass(frozen=True)
class ProfileRecord:
    nickname: str | None
    education_level: str | None
    explain_language: str
    has_tutor_profile: bool
    has_buddy_profile: bool


class ProfileRepository(Protocol):
    def get(self) -> ProfileRecord | None:
        """The user's profile, or None when the user has no row."""
        ...

    def update(self, changes: dict[str, Any]) -> ProfileRecord | None:
        """Write only `changes` and return the row after, or None when the user has no row."""
        ...


class SupabaseProfileRepository:
    def __init__(self, client: Client, user_id: str) -> None:
        self._db = client
        self._user_id = user_id

    def _has_row(self, table: str) -> bool:
        rows = self._db.table(table).select("id").eq("user_id", self._user_id).limit(1).execute()
        return bool(rows.data)

    def _record(self, row: dict[str, Any]) -> ProfileRecord:
        return ProfileRecord(
            nickname=row["nickname"],
            education_level=row["education_level"],
            explain_language=row["explain_language"],
            has_tutor_profile=self._has_row("tutor_profiles"),
            has_buddy_profile=self._has_row("buddy_profiles"),
        )

    def get(self) -> ProfileRecord | None:
        try:
            rows = (
                self._db.table("profiles")
                .select(_COLUMNS)
                .eq("user_id", self._user_id)
                .execute()
                .data
            )
            return self._record(rows[0]) if rows else None
        except Exception as error:
            raise unavailable("profiles select", error) from error

    def update(self, changes: dict[str, Any]) -> ProfileRecord | None:
        try:
            rows = (
                self._db.table("profiles")
                .update(changes)
                .eq("user_id", self._user_id)
                .execute()
                .data
            )
            return self._record(rows[0]) if rows else None
        except Exception as error:
            raise unavailable("profiles update", error) from error


def get_profile_repository(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
) -> ProfileRepository | None:
    """The repository for this user, or None without a user (the router serves the stub)."""
    if auth is None:
        return None
    return SupabaseProfileRepository(get_user_db(auth), str(auth.user_id))
