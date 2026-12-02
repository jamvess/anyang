"""The learner's self-rating of a topic in `topic_progress`, written with the user's JWT so RLS
decides (specs/features/planner/self-rating-stars.md §2.1, §5 · migration 0012).

The router depends on the `SelfRatingRepository` protocol through `get_self_rating_repository`,
so unit tests swap in a fake. A rating writes only `self_rating`, `self_rated_at` and clears
`self_checked_at`; mastery, level, d_max and attempts_n stay as practice wrote them (§2.2).
Any failure to reach or use the database becomes `DbUnavailableError` (`503 db_unavailable`).
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Any, Protocol
from uuid import UUID

from fastapi import Depends
from postgrest.exceptions import APIError
from supabase import Client

from app.auth import AuthContext, get_auth, get_user_db
from app.db.errors import unavailable
from app.models.room import ProgressTopic
from app.settings import get_settings

_UNIQUE_VIOLATION = "23505"  # Postgres: another request inserted the same (user_id, topic_id)


class TopicNotFoundError(Exception):
    """The prep is not the user's, or the topic is not in it (404 not_found)."""


class TopicExcludedError(Exception):
    """The topic is excluded from the scope (409 topic_excluded · spec §10 item 3)."""


class SelfRatingRepository(Protocol):
    def rate(self, prep_id: UUID, topic_id: UUID, stars: int) -> ProgressTopic:
        """Save the rating and return the topic as the progress card shows it now."""
        ...


class SupabaseSelfRatingRepository:
    """`connect` builds the user's client on the first query (as `SupabasePlannerRepository`), so
    a client that cannot be built is a 503 like any other failure."""

    def __init__(self, connect: Callable[[], Client], auth: AuthContext) -> None:
        self._connect = connect
        self._client: Client | None = None
        self._auth = auth

    @property
    def _db(self) -> Client:
        if self._client is None:
            self._client = self._connect()
        return self._client

    def _own(self, query: Any, topic_id: UUID) -> Any:
        # RLS already limits the rows; the user filter is defence in depth (self-review #185)
        return query.eq("topic_id", str(topic_id)).eq("user_id", str(self._auth.user_id))

    def _topic(self, prep_id: UUID, topic_id: UUID) -> dict[str, Any]:
        # exam_preps is owner_rows: a prep of another user is not visible, so it is a 404
        preps = self._db.table("exam_preps").select("id").eq("id", str(prep_id)).execute().data
        if not preps:
            raise TopicNotFoundError
        topics = (
            self._db.table("topics")
            .select("id,name,importance,status,origin")
            .eq("id", str(topic_id))
            .eq("exam_prep_id", str(prep_id))
            .execute()
            .data
        )
        if not topics:
            raise TopicNotFoundError
        if topics[0]["status"] == "excluded":
            raise TopicExcludedError
        return topics[0]

    def _write(self, prep_id: UUID, topic_id: UUID, stars: int) -> str:
        """Update the user's row, or insert the starting row of the room; returns its level."""
        now = datetime.now(UTC).isoformat()
        rating = {"self_rating": stars, "self_rated_at": now, "self_checked_at": None}
        table = self._db.table("topic_progress")
        updated = self._own(table.update(rating), topic_id).execute().data
        if updated:
            return updated[0]["level"]
        start = {
            "tenant_id": str(self._auth.tenant_id),
            "user_id": str(self._auth.user_id),
            "exam_prep_id": str(prep_id),
            "topic_id": str(topic_id),
            "mastery": get_settings().learning.bkt.p_init,
            "level": "not_started",
            "attempts_n": 0,
            "d_max": 0,
        }
        try:
            return table.insert(start | rating).execute().data[0]["level"]
        except APIError as error:
            if error.code != _UNIQUE_VIOLATION:
                raise
            # the room or a second rating inserted the row in between: update it instead
            return self._own(table.update(rating), topic_id).execute().data[0]["level"]

    def rate(self, prep_id: UUID, topic_id: UUID, stars: int) -> ProgressTopic:
        try:
            topic = self._topic(prep_id, topic_id)
            level = self._write(prep_id, topic_id, stars)
        except (TopicNotFoundError, TopicExcludedError):
            raise
        except Exception as error:
            raise unavailable("topic_progress self-rating", error) from error
        return ProgressTopic(
            id=topic["id"],
            name=topic["name"],
            mastery_stars=stars,  # just rated, so pending and shown (§2.3 item 1)
            importance=topic["importance"] or 0,
            level=level,
            review_due=False,
            origin=topic["origin"],
        )


def get_self_rating_repository(
    auth: Annotated[AuthContext | None, Depends(get_auth)],
) -> SelfRatingRepository:
    """The repository for this user; without a user `get_user_db` refuses (401)."""
    if auth is None:
        get_user_db(auth)  # raises the 401 missing_token before any query
    return SupabaseSelfRatingRepository(lambda: get_user_db(auth), auth)  # type: ignore[arg-type]
