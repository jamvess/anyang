"""What the planner and the stage machine read and write in Supabase
(specs/features/planner/planner-db.md).

Every query runs with the user's JWT so RLS decides (spec §2.1 · apps/api/CLAUDE.md "Database");
migration 0010 adds the owner policies and the guards that keep foreign keys inside the tenant.
Any failure to reach or use the database becomes `DbUnavailableError` (503 db_unavailable).

Order in the room (spec §2.3 item 3, §9): `previous_mode` → `plan()` → `record_decision` →
`save_session_stage`; after an attempt `topic_stage` + `skill_counts` → `next_step` →
`save_topic_stage`.
"""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time
from typing import Annotated, Any, Protocol
from uuid import UUID

from fastapi import Depends
from postgrest.exceptions import APIError
from supabase import Client

from app.auth import AuthContext, get_auth, get_user_db
from app.db.errors import unavailable
from app.db.room import RoomRepository, SupabaseRoomRepository, get_room_repository
from app.domain.bkt import Mode
from app.domain.exam_prep import BANGKOK, bangkok_today
from app.domain.planner import PlanFacts, PlannerDecision, PlanTopic
from app.domain.stage_machine import ParkReason, Stage
from app.settings import get_settings

_TOPIC_STAGE_COLUMNS = "stage,fail_streak,skill_coverage,parked_reason,parked_at"
_UNIQUE_VIOLATION = "23505"


@dataclass(frozen=True)
class PlannerInputs:
    """What `plan()` was given, saved with the decision (ai-orchestration.md §2.5.7)."""

    topics: tuple[PlanTopic, ...]
    facts: PlanFacts
    previous_mode: Mode | None


@dataclass(frozen=True)
class LatestDecision:
    """The newest decision of a prep: the mode the user was told and the topic it chose
    (`decision.topic_id`, None for `no_topic` · planner-room.md §2.1 items 2-3). A `review_due`
    row gives the open topic the review came before as ``topic_id`` and the topic it reviewed as
    ``review_topic_id`` (review-due.md AC-14, AC-19); other rows give None there."""

    mode: Mode
    topic_id: UUID | None
    review_topic_id: UUID | None = None


@dataclass(frozen=True)
class TopicStageFacts:
    stage: Stage | None
    fail_streak: int
    skill_coverage: dict[UUID, int]  # {skill_id: independent_correct}
    parked_reason: ParkReason | None
    parked_at: datetime | None


class PlannerRepository(Protocol):
    def record_decision(
        self,
        session_id: UUID,
        exam_prep_id: UUID,
        decision: PlannerDecision,
        inputs: PlannerInputs,
    ) -> None: ...

    def previous_mode(self, exam_prep_id: UUID) -> Mode | None:
        """Call before `record_decision` of this turn, or it returns this turn's own mode."""
        ...

    def latest_decision(
        self, exam_prep_id: UUID, session_id: UUID | None = None
    ) -> LatestDecision | None:
        """The row `previous_mode` reads, with its topic (planner-room.md §2.1 item 3); with
        ``session_id`` the newest row of that session only (§2.3 item 2)."""
        ...

    def save_session_stage(
        self,
        session_id: UUID,
        *,
        stage: Stage | None,
        mode: Mode | None,
        current_topic_id: UUID | None,
    ) -> bool: ...

    def topic_stage(self, topic_id: UUID) -> TopicStageFacts | None: ...

    def save_topic_stage(
        self,
        *,
        exam_prep_id: UUID,
        topic_id: UUID,
        stage: Stage,
        fail_streak: int,
        park_reason: ParkReason | None,
    ) -> None: ...

    def skill_counts(self, topic_id: UUID, now: datetime) -> dict[UUID, int]: ...

    def session_starts(self, exam_prep_id: UUID, since: datetime) -> list[datetime]:
        """`started_at` of the user's sessions of the prep started after ``since``
        (park-return.md §2.2 item 2)."""
        ...


# --- pure helpers ---------------------------------------------------------------------------------


def _json(value: Any) -> Any:
    """UUIDs as strings, days as ISO text (`next_review_at`, `today` · review-due.md §2.3 item
    5) and tuples as lists, everything else as it is (floats are not rounded)."""
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _json(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json(item) for item in value]
    return value


def decision_json(decision: PlannerDecision) -> dict[str, Any]:
    """Every field of the decision for `planner_decisions.decision` (spec §2.3 item 1)."""
    return _json(asdict(decision))


def inputs_json(inputs: PlannerInputs) -> dict[str, Any]:
    return {
        "topics": [_json(asdict(topic)) for topic in inputs.topics],
        "facts": _json(asdict(inputs.facts)),
        "previous_mode": inputs.previous_mode,
    }


def today_start(now: datetime) -> datetime:
    """Midnight in Bangkok of the day `now` falls on (spec §2.6 item 4 · api.md: no DST).
    A naive `now` would be read as the server's local time, so it is refused."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    return datetime.combine(bangkok_today(now), time(0), tzinfo=BANGKOK)


def count_by_skill(rows: Iterable[Mapping[str, Any]]) -> dict[UUID, int]:
    """Problems per skill; a problem without a skill is not counted (spec §2.6 item 1)."""
    return dict(Counter(UUID(row["skill_id"]) for row in rows if row["skill_id"]))


def topic_stage_changes(
    stage: Stage, fail_streak: int, park_reason: ParkReason | None, now: datetime
) -> dict[str, Any]:
    """The `topic_progress` columns a stage writes (spec §2.5 items 2, 3): a new park reason sets
    the park columns, leaving park clears them, staying parked without a new reason keeps them."""
    changes: dict[str, Any] = {"stage": stage, "fail_streak": fail_streak}
    if park_reason is not None:
        changes |= {"parked_reason": park_reason, "parked_at": now.isoformat()}
    elif stage != "park":
        changes |= {"parked_reason": None, "parked_at": None}
    return changes


def _topic_stage(row: Mapping[str, Any]) -> TopicStageFacts:
    parked_at = row["parked_at"]
    return TopicStageFacts(
        stage=row["stage"],
        fail_streak=row["fail_streak"],
        skill_coverage={UUID(skill): int(n) for skill, n in row["skill_coverage"].items()},
        parked_reason=row["parked_reason"],
        parked_at=datetime.fromisoformat(parked_at) if parked_at else None,
    )


# --- repository -----------------------------------------------------------------------------------


class SupabasePlannerRepository:
    """`connect` builds the user's client on the first query (as `SupabaseRoomRepository`), so a
    client that cannot be built is a 503 like any other failure. `tenant_id` and `user_id` come
    from the user's `AuthContext`; `p_init` is `bkt.p_init` of config/learning.yaml, the mastery
    of a `topic_progress` row this repository creates."""

    def __init__(
        self, connect: Callable[[], Client], *, tenant_id: UUID, user_id: UUID, p_init: float
    ) -> None:
        self._connect = connect
        self._client: Client | None = None
        self._tenant_id = tenant_id
        self._user_id = user_id
        self._p_init = p_init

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

    def record_decision(
        self,
        session_id: UUID,
        exam_prep_id: UUID,
        decision: PlannerDecision,
        inputs: PlannerInputs,
    ) -> None:
        def query() -> None:
            row = {
                "tenant_id": str(self._tenant_id),
                "user_id": str(self._user_id),
                "session_id": str(session_id),
                "exam_prep_id": str(exam_prep_id),
                "mode": decision.mode,
                "reason_code": decision.reason_code,
                "decision": decision_json(decision),
                "inputs": inputs_json(inputs),
            }
            self._db.table("planner_decisions").insert(row).execute()

        self._run("planner_decisions insert", query)

    def previous_mode(self, exam_prep_id: UUID) -> Mode | None:
        """The mode of the latest decision of this prep, across sessions (spec §2.3 item 2).
        Never `tutor_sessions.mode`, which is informational only (§2.4 item 2)."""
        latest = self.latest_decision(exam_prep_id)
        return latest.mode if latest else None

    def latest_decision(
        self, exam_prep_id: UUID, session_id: UUID | None = None
    ) -> LatestDecision | None:
        """The newest row of the prep by `created_at`, then `id` (spec AC-3, AC-4); with
        ``session_id`` the newest row of that session (planner-room.md §2.3 item 2). The topic of
        a `review_due` row is the open topic the review came before, with the topic it reviewed
        (review-due.md AC-14, AC-19)."""

        def query() -> LatestDecision | None:
            select = (
                self._db.table("planner_decisions")
                .select("mode,decision,reason_code")
                .eq("exam_prep_id", str(exam_prep_id))
                .eq("user_id", str(self._user_id))
            )
            if session_id is not None:
                select = select.eq("session_id", str(session_id))
            rows = (
                select.order("created_at", desc=True).order("id", desc=True).limit(1).execute().data
            )
            if not rows:
                return None
            decided = rows[0].get("decision") or {}
            review = rows[0].get("reason_code") == "review_due"
            topic = decided.get("reason_topic_id" if review else "topic_id")
            reviewed = decided.get("topic_id") if review else None
            return LatestDecision(
                rows[0]["mode"],
                UUID(str(topic)) if topic else None,
                UUID(str(reviewed)) if reviewed else None,
            )

        return self._run("planner_decisions select", query)

    def save_session_stage(
        self,
        session_id: UUID,
        *,
        stage: Stage | None,
        mode: Mode | None,
        current_topic_id: UUID | None,
    ) -> bool:
        """False when no open session of this user has the id (spec §2.4 item 1)."""
        rows = self._run(
            "tutor_sessions stage",
            lambda: (
                self._db.table("tutor_sessions")
                .update(
                    {
                        "stage": stage,
                        "mode": mode,
                        "current_topic_id": str(current_topic_id) if current_topic_id else None,
                    }
                )
                .eq("id", str(session_id))
                .is_("ended_at", "null")
                .execute()
                .data
            ),
        )
        return bool(rows)  # PostgREST returns the updated rows

    def topic_stage(self, topic_id: UUID) -> TopicStageFacts | None:
        def query() -> TopicStageFacts | None:
            rows = (
                self._db.table("topic_progress")
                .select(_TOPIC_STAGE_COLUMNS)
                .eq("user_id", str(self._user_id))
                .eq("topic_id", str(topic_id))
                .limit(1)
                .execute()
                .data
            )
            return _topic_stage(rows[0]) if rows else None

        return self._run("topic_progress select", query)

    def save_topic_stage(
        self,
        *,
        exam_prep_id: UUID,
        topic_id: UUID,
        stage: Stage,
        fail_streak: int,
        park_reason: ParkReason | None,
    ) -> None:
        """Update first; insert with `mastery = bkt.p_init` only when the topic has no row. An
        upsert of the whole row would overwrite `mastery`, which BKT owns (spec §2.5 item 2).
        When another request creates the row between the two (a double submit, or the BKT
        upsert of the same attempt), the insert hits the primary key and the update runs again."""
        changes = topic_stage_changes(stage, fail_streak, park_reason, datetime.now(UTC))

        def update() -> bool:
            return bool(
                self._db.table("topic_progress")
                .update(changes)
                .eq("user_id", str(self._user_id))
                .eq("topic_id", str(topic_id))
                .execute()
                .data
            )

        def query() -> None:
            if update():
                return
            row = {
                "tenant_id": str(self._tenant_id),
                "user_id": str(self._user_id),
                "exam_prep_id": str(exam_prep_id),
                "topic_id": str(topic_id),
                "mastery": self._p_init,
                **changes,
            }
            try:
                self._db.table("topic_progress").insert(row).execute()
            except APIError as error:
                if error.code != _UNIQUE_VIOLATION or not update():
                    raise

        self._run("topic_progress stage", query)

    def skill_counts(self, topic_id: UUID, now: datetime) -> dict[UUID, int]:
        """Problems of the topic served since midnight in Bangkok in the user's own sessions,
        per skill (spec §2.6). `problems` has no `user_id` and its RLS shows the whole tenant, so
        the inner join to `tutor_sessions` (owner RLS) is also filtered on this user."""

        start = today_start(now).isoformat()  # a naive now is a caller bug, not a 503

        def query() -> dict[UUID, int]:
            rows = (
                self._db.table("problems")
                .select("skill_id,tutor_sessions!inner(user_id)")
                .eq("topic_id", str(topic_id))
                .gte("created_at", start)
                .eq("tutor_sessions.user_id", str(self._user_id))
                .execute()
                .data
            )
            return count_by_skill(rows)

        return self._run("problems count", query)

    def session_starts(self, exam_prep_id: UUID, since: datetime) -> list[datetime]:
        """park-return.md §2.2 item 2: the sessions of the prep started strictly after ``since``
        (`tutor_sessions` has owner RLS; the filter on this user is kept as in `skill_counts`)."""

        def query() -> list[datetime]:
            rows = (
                self._db.table("tutor_sessions")
                .select("started_at")
                .eq("exam_prep_id", str(exam_prep_id))
                .eq("user_id", str(self._user_id))
                .gt("started_at", since.isoformat())
                .order("started_at")
                .execute()
                .data
            )
            return [datetime.fromisoformat(r["started_at"]) for r in rows]

        return self._run("tutor_sessions starts", query)


def get_planner_repository(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
) -> PlannerRepository | None:
    """The repository for this user, or None without a user (spec §2.1 item 2)."""
    if auth is None:
        return None
    return SupabasePlannerRepository(
        lambda: get_user_db(auth),
        tenant_id=auth.tenant_id,
        user_id=auth.user_id,
        p_init=get_settings().learning.bkt.p_init,
    )


def get_room_planner_repository(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
    room: Annotated[RoomRepository | None, Depends(get_room_repository)],
) -> PlannerRepository | None:
    """The planner's rows for the room (planner-room.md §2): with a user and the Supabase room
    repository, sharing its client; None otherwise, like `get_problem_repository`, so tests that
    fake only the room keep it as it was."""
    if auth is None or not isinstance(room, SupabaseRoomRepository):
        return None
    return SupabasePlannerRepository(
        room.client,
        tenant_id=auth.tenant_id,
        user_id=auth.user_id,
        p_init=get_settings().learning.bkt.p_init,
    )
