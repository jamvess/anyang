"""The intent router of the tutor room on the database (specs/features/tutor/intent-router.md ·
SA-09, TM-05).

Code tells the distress phrases of config/messages.yaml without a model (§2.2 item 1); the
indirect ones and the other intents come from `route_intent` (§2.2 item 3). A distress message
gets the fixed reply of config/messages.yaml, never a model's words (§2.3). Every failure of
`route_intent` is `other`: the room goes on as it did before this feature.

A question outside the scope is `off_scope` (off-scope-question.md §2.1 · SM-10): the model
compares the message with the topic names of the exam prep, and code allows the intent only
when it could read them.
"""

import logging
from collections.abc import AsyncIterator
from uuid import UUID

from starlette.concurrency import run_in_threadpool

from app.ai.call_context import AICallContext
from app.ai.gateway import Gateway
from app.auth import AuthContext
from app.db.errors import DbUnavailableError
from app.db.room import RoomRepository, SessionRecord
from app.db.room_problems import ProblemRepository
from app.domain.intent import NO_TOPICS, SAVED_INTENTS, UNKNOWN_SCOPE, Intent, Scope
from app.models.room import DoneEvent, TokenEvent
from app.models.tutor_ai import RouteIntent
from app.request_context import get_request_id
from app.services import room_db
from app.services.room_problems import usable_topics
from app.services.tutor_turn import Event, call_scope
from app.settings import get_settings

log = logging.getLogger(__name__)

# Where the distress came from, for the log line (§2.3 item 5).
PHRASE = "phrase"
ROUTE_INTENT = "route_intent"


async def read_scope(problems: ProblemRepository, session: SessionRecord) -> Scope:
    """off-scope-question.md §2.1 items 1-3. A failure is logged: nothing is outside a scope
    the room does not know."""
    try:
        topics = await run_in_threadpool(lambda: problems.list_topics(session.exam_prep_id))
    except DbUnavailableError:
        log.warning(
            "scope not read for the router (request_id=%s, session_id=%s)",
            get_request_id(),
            session.id,
        )
        return UNKNOWN_SCOPE

    def lines(names: list[str]) -> str:
        return "\n".join(" ".join(name.split()) for name in names) or NO_TOPICS

    return Scope(
        lines([t.name for t in usable_topics(topics)]),
        lines([t.name for t in topics if t.status == "excluded"]),
        tuple(topics),
    )


async def route_intent(
    gateway: Gateway,
    problem: str,
    conversation: str,
    message: str,
    scope: Scope,
    call_context: AICallContext | None,
) -> Intent:
    """§2.2 item 3: the intent of a typed message; `other` when the call fails in any way, or
    when it is `off_scope` with no known scope (off-scope-question.md §2.1 item 3)."""
    values = {
        "topics": scope.topics,
        "excluded_topics": scope.excluded,
        "problem": problem,
        "conversation": conversation,
        "message": message,
    }
    try:
        with call_scope(call_context):
            result = await gateway.call("route_intent", values, RouteIntent)
    except Exception:
        log.warning("route_intent failed; the message goes on as other", exc_info=True)
        return "other"
    if result.intent == "off_scope" and scope.topics == NO_TOPICS:
        return "other"
    return result.intent


def saved_intent(intent: Intent) -> str | None:
    """§2.5: the value of `messages.intent` for the user's message (`other` is null)."""
    return intent if intent in SAVED_INTENTS else None


async def set_intent(
    repo: RoomRepository, session: SessionRecord, message_id: UUID, intent: str
) -> None:
    """§2.5: the intent of a user message saved before the router answered. A failure is
    logged and the room goes on: the reply matters more than the tag."""
    try:
        await run_in_threadpool(lambda: repo.set_intent(message_id, intent))
    except DbUnavailableError:
        log.warning(
            "message intent not saved (request_id=%s, session_id=%s)", get_request_id(), session.id
        )


def distress_reply() -> str:
    """§2.3 item 2: the same words for every persona, from config."""
    return get_settings().messages.room.distress_reply


def log_distress(source: str, session_id: UUID | None) -> None:
    """§2.3 item 5: one line, never the user's words (no judgment · private)."""
    log.info(
        "distress reply sent (source=%s, request_id=%s, session_id=%s)",
        source,
        get_request_id(),
        session_id,
    )


async def distress_events(
    repo: RoomRepository, auth: AuthContext, session: SessionRecord, source: str
) -> AsyncIterator[Event]:
    """§2.3 items 1, 4: token (the fixed reply) → done with its id. The user's message is saved
    before the stream, with its intent; nothing else is read or written."""
    log_distress(source, session.id)
    reply = distress_reply()
    yield "token", TokenEvent(speaker="tutor", text=reply)
    ids = await room_db.save_tutor(repo, auth, session, reply)
    yield "done", DoneEvent(message_ids=ids)
