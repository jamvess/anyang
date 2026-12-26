"""What the buddy reads and writes in Supabase (specs/features/tutor/buddy-room.md §2.2, §2.3, §3).

Every query runs with the user's JWT so RLS decides (apps/api/CLAUDE.md "Database"): migration
0019 lets a user read and insert the `buddy_events` of their own sessions only. Any failure to
reach or use the database becomes `DbUnavailableError`; the room decides what that means (§2.6).
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Protocol
from uuid import UUID

from fastapi import Depends
from pydantic import ValidationError
from supabase import Client

from app.auth import AuthContext, get_auth
from app.db.errors import unavailable
from app.db.room import RoomRepository, SupabaseRoomRepository, get_room_repository
from app.domain.buddy import Mistake
from app.models.scope_ai import CommonMistake

# The roles whose seed is a document's trap or mistake, used once per user (buddy-rules §10 item 4).
SEEDED_ROLES = ("ask_trap", "wrong_demo")


@dataclass(frozen=True)
class BuddyEventFacts:
    """One `buddy_events` row of a session: the quota counts it per topic (§2.2)."""

    topic_id: UUID | None
    role: str
    seed: str | None


class BuddyRepository(Protocol):
    def session_events(self, session_id: UUID) -> list[BuddyEventFacts]: ...

    def used_seeds(self) -> frozenset[str]:
        """The seeds of the user's `ask_trap` and `wrong_demo` rows, every session."""
        ...

    def traps(self, skill_id: UUID) -> list[str]:
        """`past_exam_questions.trap` of the skill, not empty, in exam order (§2.2)."""
        ...

    def mistakes(self, skill_id: UUID) -> list[Mistake]: ...

    def user_error_types(self, skill_id: UUID) -> frozenset[str]: ...

    def wrong_counts(self, topic_id: UUID) -> dict[UUID, int]:
        """Wrong attempts of the user per skill of the topic (§2.3)."""
        ...

    def buddy_muted(self, session_id: UUID) -> bool: ...

    def add_event(self, **fields: Any) -> None:
        """One row: session_id, topic_id, role, trigger, seed (`{"text": …}` or None),
        message_id; the tenant is the repository's."""
        ...


def _seed_text(seed: Any) -> str | None:
    if isinstance(seed, dict) and isinstance(seed.get("text"), str):
        return seed["text"]
    return None


def _uuid(value: Any) -> UUID | None:
    return UUID(str(value)) if value is not None else None


class SupabaseBuddyRepository:
    """`connect` builds the user's client on the first query (as `SupabasePlannerRepository`)."""

    def __init__(self, connect: Callable[[], Client], *, tenant_id: UUID, user_id: UUID) -> None:
        self._connect = connect
        self._client: Client | None = None
        self._tenant_id = tenant_id
        self._user_id = user_id

    @property
    def _db(self) -> Client:
        if self._client is None:
            self._client = self._connect()
        return self._client

    def _run[T](self, what: str, query: Callable[[], T]) -> T:
        try:
            return query()
        except Exception as error:
            raise unavailable(what, error) from error

    def session_events(self, session_id: UUID) -> list[BuddyEventFacts]:
        def query() -> list[BuddyEventFacts]:
            rows = (
                self._db.table("buddy_events")
                .select("topic_id,role,seed")
                .eq("session_id", str(session_id))
                .execute()
                .data
            )
            return [
                BuddyEventFacts(_uuid(r["topic_id"]), r["role"], _seed_text(r["seed"]))
                for r in rows
            ]

        return self._run("buddy_events select", query)

    def used_seeds(self) -> frozenset[str]:
        def query() -> frozenset[str]:
            # owner_select (0019) keeps the rows of this user's sessions only
            rows = (
                self._db.table("buddy_events")
                .select("seed")
                .in_("role", list(SEEDED_ROLES))
                .execute()
                .data
            )
            return frozenset(t for r in rows if (t := _seed_text(r["seed"])) is not None)

        return self._run("buddy_events seeds", query)

    def traps(self, skill_id: UUID) -> list[str]:
        def query() -> list[str]:
            rows = (
                self._db.table("past_exam_questions")
                .select("trap")
                .eq("skill_id", str(skill_id))
                .not_.is_("trap", "null")
                .order("page_no", nullsfirst=False)
                .order("q_no")
                .order("id")
                .execute()
                .data
            )
            return [r["trap"].strip() for r in rows if r["trap"] and r["trap"].strip()]

        return self._run("past_exam_questions traps", query)

    def mistakes(self, skill_id: UUID) -> list[Mistake]:
        def query() -> list[Any]:
            rows = (
                self._db.table("topic_skills")
                .select("common_mistakes")
                .eq("id", str(skill_id))
                .execute()
                .data
            )
            return rows[0]["common_mistakes"] if rows else []

        found = []
        for item in self._run("topic_skills mistakes", query) or []:
            try:  # a value that does not parse is skipped (§2.2)
                mistake = CommonMistake.model_validate(item)
            except ValidationError:
                continue
            found.append(Mistake(mistake.error_type, mistake.text))
        return found

    def user_error_types(self, skill_id: UUID) -> frozenset[str]:
        def query() -> frozenset[str]:
            rows = (
                self._db.table("attempts")
                .select("error_type")
                .eq("user_id", str(self._user_id))
                .eq("skill_id", str(skill_id))
                .not_.is_("error_type", "null")
                .execute()
                .data
            )
            return frozenset(r["error_type"] for r in rows)

        return self._run("attempts error types", query)

    def wrong_counts(self, topic_id: UUID) -> dict[UUID, int]:
        def query() -> dict[UUID, int]:
            rows = (
                self._db.table("attempts")
                .select("skill_id")
                .eq("user_id", str(self._user_id))
                .eq("topic_id", str(topic_id))
                .eq("is_correct", False)
                .not_.is_("skill_id", "null")
                .execute()
                .data
            )
            return dict(Counter(UUID(r["skill_id"]) for r in rows))

        return self._run("attempts wrong counts", query)

    def buddy_muted(self, session_id: UUID) -> bool:
        def query() -> bool:
            rows = (
                self._db.table("tutor_sessions")
                .select("buddy_muted")
                .eq("id", str(session_id))
                .execute()
                .data
            )
            return bool(rows and rows[0]["buddy_muted"])

        return self._run("tutor_sessions buddy_muted", query)

    def add_event(self, **fields: Any) -> None:
        def query() -> None:
            message_id = fields.get("message_id")
            topic_id = fields.get("topic_id")
            row = {
                "tenant_id": str(self._tenant_id),
                "session_id": str(fields["session_id"]),
                "topic_id": str(topic_id) if topic_id is not None else None,
                "role": fields["role"],
                "trigger": fields["trigger"],
                "seed": fields.get("seed"),
                "message_id": str(message_id) if message_id is not None else None,
            }
            self._db.table("buddy_events").insert(row).execute()

        self._run("buddy_events insert", query)


def get_buddy_repository(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
    room: Annotated[RoomRepository | None, Depends(get_room_repository)],
) -> BuddyRepository | None:
    """The buddy's rows for the room: with a user and the Supabase room repository, sharing its
    client; None otherwise (no buddy · spec AC-16), like `get_room_planner_repository`."""
    if auth is None or not isinstance(room, SupabaseRoomRepository):
        return None
    return SupabaseBuddyRepository(room.client, tenant_id=auth.tenant_id, user_id=auth.user_id)
