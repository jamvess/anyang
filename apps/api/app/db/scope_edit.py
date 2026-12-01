"""Scope edit by chat in the database, read and written with the user's JWT so RLS decides
(specs/features/scope/scope-edit-chat.md §2.1, §2.4, §2.5, §2.8 · migration 0013).

The routers depend on the `ScopeEditRepository` protocol through `get_scope_edit_repository`, so
unit tests swap in a fake. An edit is written all at once by `public.apply_scope_edit`
(security invoker). Any failure to reach or use the database becomes `DbUnavailableError`.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Protocol
from uuid import UUID

from fastapi import Depends
from supabase import Client

from app.auth import AuthContext, get_auth, get_user_db
from app.db.errors import unavailable
from app.domain.scope_edit import EditPlan, EditSkill, EditTopic
from app.domain.stars import ExamIn

_TOPIC_COLUMNS = (
    "id,name,order_index,importance,importance_source,importance_reason,status,origin,"
    "prereq_ids,signal_r"
)


@dataclass(frozen=True)
class EditFacts:
    """What one edit needs: the topics and skills, and the inputs of compute_importance."""

    topics: list[EditTopic]
    skills: list[EditSkill]
    page_counts: dict[UUID, int]
    exams: list[ExamIn]
    appearances: set[tuple[str, str]]


@dataclass(frozen=True)
class ChangeRow:
    id: UUID
    topic_id: UUID | None
    topic_name: str
    op: str
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    reason: str | None
    actor: str
    created_at: datetime


class ScopeEditRepository(Protocol):
    def edit_facts(self, prep_id: UUID) -> EditFacts | None:
        """None when the prep is not the user's (404)."""
        ...

    def recent_messages(self, prep_id: UUID, turns: int) -> list[tuple[str, str]]:
        """(role, content) of the last ``turns`` turns, oldest first."""
        ...

    def apply(self, prep_id: UUID, plan: EditPlan) -> None: ...

    def add_messages(self, prep_id: UUID, messages: list[tuple[str, str]]) -> None: ...

    def list_changes(self, prep_id: UUID) -> list[ChangeRow]:
        """Rows after the last confirm (all if never confirmed), oldest first."""
        ...


def _uuid(value: Any) -> UUID | None:
    return UUID(str(value)) if value else None


def _topic(row: dict[str, Any]) -> EditTopic:
    signal = row.get("signal_r")
    return EditTopic(
        id=UUID(str(row["id"])),
        name=row["name"],
        order=row["order_index"],
        importance=row["importance"],
        importance_source=row["importance_source"],
        importance_reason=row["importance_reason"],
        status=row["status"],
        origin=row["origin"],
        prereq_ids=tuple(UUID(str(p)) for p in row.get("prereq_ids") or ()),
        signal_r=None if signal is None else float(signal),
    )


def plan_rows(plan: EditPlan) -> dict[str, Any]:
    """The arguments of apply_scope_edit (0013), besides the prep."""
    return {
        "p_topics": [
            {
                "id": str(t.id),
                "name": t.name,
                "order_index": t.order,
                "importance": t.importance,
                "importance_reason": t.importance_reason,
                "importance_source": t.importance_source,
                "signal_r": t.signal_r,
                "status": t.status,
                "origin": t.origin,
                "prereq_ids": [str(p) for p in t.prereq_ids],
            }
            for t in plan.topics
        ],
        "p_skills": [{"id": str(s.id), "excluded": s.excluded} for s in plan.skills],
        "p_changes": [
            {
                "topic_id": str(c.topic_id),
                "op": c.op,
                "before": c.before,
                "after": c.after,
                "reason": c.reason,
                "actor": c.actor,
            }
            for c in plan.changes
        ],
    }


class SupabaseScopeEditRepository:
    """`connect` builds the user's client on the first query, so a client that cannot be built
    is a 503 like any other failure."""

    def __init__(self, connect: Callable[[], Client], auth: AuthContext) -> None:
        self._connect = connect
        self._client: Client | None = None
        self._auth = auth

    def _db(self) -> Client:
        if self._client is None:
            self._client = self._connect()
        return self._client

    def _run[T](self, what: str, query: Callable[[], T]) -> T:
        try:
            return query()
        except Exception as error:  # network, PostgREST, unexpected row shape
            raise unavailable(f"scope edit {what}", error) from error

    def _prep(self, prep_id: UUID) -> dict[str, Any] | None:
        rows = (
            self._db()
            .table("exam_preps")
            .select("id,active_scope_version_id")
            .eq("id", str(prep_id))
            .execute()
            .data
        )
        return rows[0] if rows else None

    def _in(self, table: str, columns: str, key: str, ids: Sequence[str]) -> list[dict[str, Any]]:
        if not ids:
            return []
        return self._db().table(table).select(columns).in_(key, list(ids)).execute().data

    def _skills(self, topic_ids: list[str]) -> list[EditSkill]:
        rows = self._in(
            "topic_skills", "id,topic_id,name,exam_freq,excluded", "topic_id", topic_ids
        )
        return [
            EditSkill(
                UUID(str(s["id"])),
                UUID(str(s["topic_id"])),
                s["name"],
                s["exam_freq"],
                s["excluded"],
            )
            for s in rows
        ]

    def _page_counts(self, topics: list[EditTopic]) -> dict[UUID, int]:
        """Distinct (file, page) of each topic's sources (compute-importance.md "ผู้เรียก")."""
        pages: dict[UUID, set[tuple[str, int]]] = {t.id: set() for t in topics}
        rows = self._in(
            "topic_sources",
            "topic_id,material_id,page_from,page_to",
            "topic_id",
            [str(t.id) for t in topics],
        )
        for s in rows:
            pages[UUID(str(s["topic_id"]))].update(
                (str(s["material_id"]), p) for p in range(s["page_from"], s["page_to"] + 1)
            )
        return {topic_id: len(found) for topic_id, found in pages.items()}

    def _exams(self, prep_id: UUID) -> list[ExamIn]:
        rows = (
            self._db()
            .table("materials")
            .select("id,relevance_weight")
            .eq("exam_prep_id", str(prep_id))
            .eq("kind", "past_exam")
            .eq("status", "ready")
            .execute()
            .data
        )
        return [ExamIn(str(m["id"]), float(m["relevance_weight"])) for m in rows]

    def edit_facts(self, prep_id: UUID) -> EditFacts | None:
        def query() -> EditFacts | None:
            if self._prep(prep_id) is None:
                return None
            rows = (
                self._db()
                .table("topics")
                .select(_TOPIC_COLUMNS)
                .eq("exam_prep_id", str(prep_id))
                .execute()
                .data
            )
            topics = [_topic(r) for r in rows]
            exams = self._exams(prep_id)
            questions = self._in(
                "past_exam_questions",
                "topic_id,material_id",
                "material_id",
                [e.material_id for e in exams],
            )
            appearances = {
                (str(q["topic_id"]), str(q["material_id"]))
                for q in questions
                if q["topic_id"] is not None
            }
            return EditFacts(
                topics,
                self._skills([str(t.id) for t in topics]),
                self._page_counts(topics),
                exams,
                appearances,
            )

        return self._run("facts", query)

    def recent_messages(self, prep_id: UUID, turns: int) -> list[tuple[str, str]]:
        def query() -> list[tuple[str, str]]:
            rows = (
                self._db()
                .table("scope_messages")
                .select("role,content")
                .eq("exam_prep_id", str(prep_id))
                .order("created_at", desc=True)
                .limit(2 * turns)
                .execute()
                .data
            )
            return [(r["role"], r["content"]) for r in reversed(rows)]

        return self._run("messages", query)

    def apply(self, prep_id: UUID, plan: EditPlan) -> None:
        args = {"p_exam_prep_id": str(prep_id), **plan_rows(plan)}
        self._run("apply", lambda: self._db().rpc("apply_scope_edit", args).execute())

    def add_messages(self, prep_id: UUID, messages: list[tuple[str, str]]) -> None:
        # One insert gives every row the same now(): explicit, increasing times keep the order.
        start = datetime.now(UTC)
        rows = [
            {
                "tenant_id": str(self._auth.tenant_id),
                "user_id": str(self._auth.user_id),
                "exam_prep_id": str(prep_id),
                "role": role,
                "content": content,
                "created_at": (start + timedelta(microseconds=n)).isoformat(),
            }
            for n, (role, content) in enumerate(messages)
        ]
        self._run(
            "save messages", lambda: self._db().table("scope_messages").insert(rows).execute()
        )

    def list_changes(self, prep_id: UUID) -> list[ChangeRow]:
        def query() -> list[ChangeRow]:
            prep = self._prep(prep_id)
            if prep is None:
                return []
            rows = (
                self._db()
                .table("scope_changes")
                .select("id,topic_id,op,before,after,reason,actor,created_at")
                .eq("exam_prep_id", str(prep_id))
                .order("created_at")
            )
            confirmed_at = self._confirmed_at(prep.get("active_scope_version_id"))
            if confirmed_at is not None:
                rows = rows.gt("created_at", confirmed_at)
            data = rows.execute().data
            topic_ids = sorted({str(r["topic_id"]) for r in data if r["topic_id"]})
            names = {
                str(t["id"]): t["name"] for t in self._in("topics", "id,name", "id", topic_ids)
            }
            return [
                ChangeRow(
                    id=UUID(str(r["id"])),
                    topic_id=_uuid(r["topic_id"]),
                    topic_name=names.get(str(r["topic_id"]), ""),
                    op=r["op"],
                    before=r["before"],
                    after=r["after"],
                    reason=r["reason"],
                    actor=r["actor"],
                    created_at=datetime.fromisoformat(str(r["created_at"])),
                )
                for r in data
            ]

        return self._run("changes", query)

    def _confirmed_at(self, version_id: Any) -> str | None:
        if not version_id:
            return None
        rows = (
            self._db()
            .table("scope_versions")
            .select("confirmed_at")
            .eq("id", str(version_id))
            .execute()
            .data
        )
        return rows[0]["confirmed_at"] if rows else None


def get_scope_edit_repository(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
) -> ScopeEditRepository | None:
    """The repository for this user, or None without a user (the router keeps the stubs)."""
    if auth is None:
        return None
    return SupabaseScopeEditRepository(lambda: get_user_db(auth), auth)
