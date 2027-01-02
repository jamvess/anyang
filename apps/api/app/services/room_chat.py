"""A typed message in the room (tutor-reply-stream.md · demo-room.md §2 C, E, G).

With a pending problem on a local machine, `typed_answer` first decides whether the message is
the answer, or gives up (§2 K); an answer is checked like a photo (photo_check.typed_answer_events),
a give-up gets the solution (photo_check.give_up_events). Otherwise
the tutor replies, knowing the problem and the recent conversation. Everything happens inside
the SSE stream, so a failure ends in a reply, never in an HTTP error.

On the database (``route=True``) `route_intent` runs with `typed_answer`: a distress message gets
the fixed reply and the problem stays pending; another intent is set on the message, which is
saved before either model is asked (intent-router.md §2.2 item 3, §2.3, §2.5 · self-review #209).
A question outside the scope gets a short answer and a fixed line (off-scope-question.md §2.4).
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import aclosing

from app.ai.call_context import AICallContext
from app.ai.gateway import Gateway
from app.domain.intent import UNKNOWN_SCOPE, Intent, Scope
from app.models.check import TypedAnswer
from app.models.room import DoneEvent, TokenEvent
from app.services import room_intent
from app.services.photo_check import give_up_events, typed_answer_events
from app.services.room_state import STUDENT, TUTOR, RoomState, conversation_text
from app.services.tutor_turn import (
    NO_PROBLEM,
    OFF_SCOPE_REPLY,
    TUTOR_REPLY,
    Event,
    answer_guard,
    call_scope,
    off_scope_line,
    reply_events,
)

log = logging.getLogger(__name__)


async def text_message_events(
    gateway: Gateway,
    state: RoomState,
    key: str,
    text: str,
    local: bool,
    call_context: AICallContext | None = None,
    route: bool = False,
) -> AsyncIterator[Event]:
    pending = await state.pending_problem(key)
    # The pending problem without its reference (AM-13 · demo-room.md §2 C).
    problem = pending.problem.text if pending else NO_PROBLEM
    # Earlier turns only: the message being answered goes in `message` (§2 E item 4).
    conversation = conversation_text(await state.conversation(key))
    # Saved first: a client that leaves while the models think still has its message (TM-13).
    saved = await state.remember(key, STUDENT, text)

    intent: Intent = "other"
    scope = UNKNOWN_SCOPE
    if local and pending:
        typed, intent, scope = await _read(
            gateway, state, key, problem, conversation, text, call_context, route
        )
        if (tag := room_intent.saved_intent(intent)) is not None:
            await state.set_intent(key, saved, tag)
        if intent == "distress":  # wins over an answer and a give-up (intent-router.md AC-7, 8)
            async with aclosing(_distress(state, key, call_context)) as care:
                async for event in care:
                    yield event
            return
        if typed is not None:
            # A photo preview still waiting for this problem would check it a second time.
            await state.take_preview(key)
            if typed.give_up:  # wins over an answer in the same message (§2 K item 6)
                events = give_up_events(gateway, state, key, pending, call_context)
            else:
                events = typed_answer_events(
                    gateway, state, key, pending, list(typed.lines), call_context
                )
            async with aclosing(events) as stream:
                async for event in stream:
                    yield event
            return

    async def remember_reply(reply: str) -> AsyncIterator[Event]:
        # Only a finished reply is the tutor speaking (tutor_events calls this then).
        line = off_scope_line(pending is not None) if intent == "off_scope" else ""
        await state.remember(key, TUTOR, reply + line)
        if line:
            yield "token", TokenEvent(speaker="tutor", text=line)

    # What the student typed is not checked, so the tutor may not repeat it as the answer
    # (answer-leak-stream.md §2.4).
    guard = answer_guard(pending.problem) if pending else None
    inputs = await state.tutor_voice(key)
    if pending and intent != "off_scope":  # the short answer needs no sheet (sheet-method.md AC-9)
        sheet = await state.sheet(key, pending.topic_id, scope)
        inputs = {**inputs, **sheet, "topics": scope.topics}
    async with aclosing(
        reply_events(
            gateway,
            text,
            call_context,
            problem,
            conversation,
            remember_reply,
            guard,
            inputs,
            OFF_SCOPE_REPLY if intent == "off_scope" else TUTOR_REPLY,
        )
    ) as events:
        async for event in events:
            yield event


async def _read(
    gateway: Gateway,
    state: RoomState,
    key: str,
    problem: str,
    conversation: str,
    text: str,
    call_context: AICallContext | None,
    route: bool,
) -> tuple[TypedAnswer | None, Intent, Scope]:
    """`typed_answer`, and `route_intent` at the same time when the room routes (§2.2 item 3:
    no extra wait while a problem is pending). The scope is read on the router's side only, so
    an answer does not wait for it (off-scope-question.md §2.1 item 4)."""

    async def routed() -> tuple[Intent, Scope]:
        scope = await state.scope(key)
        intent = await room_intent.route_intent(
            gateway, problem, conversation, text, scope, call_context
        )
        return intent, scope

    if not route:
        typed = await _typed_answer(gateway, problem, conversation, text, call_context)
        return typed, "other", UNKNOWN_SCOPE
    typed, (intent, scope) = await asyncio.gather(
        _typed_answer(gateway, problem, conversation, text, call_context),
        routed(),
    )
    return typed, intent, scope


async def _distress(
    state: RoomState, key: str, call_context: AICallContext | None
) -> AsyncIterator[Event]:
    """intent-router.md §2.3: the fixed reply; nothing is checked, so the problem stays."""
    room_intent.log_distress(
        room_intent.ROUTE_INTENT, call_context.session_id if call_context else None
    )
    reply = room_intent.distress_reply()
    yield "token", TokenEvent(speaker="tutor", text=reply)
    saved = await state.remember(key, TUTOR, reply)
    yield "done", DoneEvent(message_ids=[saved] if saved is not None else [])


async def _typed_answer(
    gateway: Gateway,
    problem: str,
    conversation: str,
    text: str,
    call_context: AICallContext | None,
) -> TypedAnswer | None:
    """What `typed_answer` read, when the message gives up (§2 K item 6) or is an answer with
    lines (blank ones do not count, as for a photo); None when it is neither, or when
    `typed_answer` fails in any way: the tutor replies instead (§2 G)."""
    values = {"problem": problem, "conversation": conversation, "message": text}
    try:
        with call_scope(call_context):
            result = await gateway.call("typed_answer", values, TypedAnswer)
    except Exception:
        log.warning("typed_answer failed; the tutor replies instead", exc_info=True)
        return None
    if result.give_up:
        return result
    lines = [line.strip() for line in result.lines if line.strip()]
    if result.is_answer and lines:
        return result.model_copy(update={"lines": lines})
    return None
