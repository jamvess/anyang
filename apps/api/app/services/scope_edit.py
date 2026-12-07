"""Scope edit by chat with a token (specs/features/scope/scope-edit-chat.md §2.1, §2.6, §2.8).

A8 `scope_edit` turns the message into actions; app/domain/scope_edit.py checks and plans them;
the repository writes the plan at once. Only then does the user see `scope_patch` and the reply.
A refused message never shows the model's reply, only the retry message of code (§2.2a · AC-12b).
"""

import logging
import uuid
from collections.abc import AsyncIterator

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app.ai.call_context import AICallContext
from app.ai.gateway import Gateway
from app.db.errors import DB_DOWN_MESSAGE, DbUnavailableError
from app.db.scope_edit import ChangeRow, EditFacts, ScopeConflictError, ScopeEditRepository
from app.domain.scope_edit import (
    Action,
    EditPlan,
    Keys,
    Refusal,
    importance_input,
    keys_of,
    patches,
    plan_edit,
    retry_message,
    with_importance,
)
from app.domain.stars import compute_importance
from app.models.room import DoneEvent, ErrorEvent, TokenEvent
from app.models.scope import ScopeChange, ScopePatchChanges, ScopePatchEvent
from app.models.scope_ai import ScopeEditResult
from app.services.room_state import conversation_text
from app.services.tutor_turn import call_scope
from app.settings import get_settings

log = logging.getLogger(__name__)

AI_UNAVAILABLE = ErrorEvent(code="ai_unavailable", message="The reply stopped before it finished")
DB_UNAVAILABLE = ErrorEvent(code="db_unavailable", message=DB_DOWN_MESSAGE)
_SPEAKER = {"user": "นักเรียน", "tutor": "ติวเตอร์"}  # the labels of the prompt's <conversation>
_ORIGIN = {"doc": "จากเอกสาร", "user": "เพิ่มเอง"}


def is_ready(facts: EditFacts) -> bool:
    """The rule of GET /scope: topics exist and every importance is computed (409 otherwise)."""
    return bool(facts.topics) and all(t.importance is not None for t in facts.topics)


def topics_text(facts: EditFacts, keys: Keys) -> str:
    """§2.1 item 3: one line per topic by key, its skills indented below it."""
    topic_key = {topic_id: key for key, topic_id in keys.topics.items()}
    skill_key = {skill_id: key for key, skill_id in keys.skills.items()}
    skill_rank = {skill_id: n for n, skill_id in enumerate(keys.skills.values())}
    lines = []
    for topic in sorted(facts.topics, key=lambda t: t.order):
        excluded = "ตัดออก" if topic.status == "excluded" else "อยู่ในขอบเขต"
        lines.append(
            f"{topic_key[topic.id]} · {topic.name} · ความสำคัญ {topic.importance}/3 · "
            f"{excluded} · {_ORIGIN[topic.origin]}"
        )
        # by key order, not by the key string: t1.s2 before t1.s10 (AC-38)
        skills = sorted(
            (s for s in facts.skills if s.topic_id == topic.id), key=lambda s: skill_rank[s.id]
        )
        for skill in skills:
            skipped = "ข้าม" if skill.excluded else "ทำ"
            lines.append(f"  {skill_key[skill.id]} · {skill.name} · {skipped}")
    return "\n".join(lines)


def _plan(facts: EditFacts, keys: Keys, result: ScopeEditResult) -> EditPlan | Refusal:
    actions = [Action(a.op, a.topic, a.value, a.reason) for a in result.actions]
    cfg = get_settings()
    plan = plan_edit(facts.topics, facts.skills, keys, actions, cfg.ai.guards, uuid.uuid4)
    if isinstance(plan, Refusal) or not plan.recompute:
        return plan
    results = compute_importance(
        importance_input(plan, facts.page_counts),
        facts.exams,
        facts.appearances,
        cfg.learning.stars,
    )
    return with_importance(plan, results, facts.topics)


async def chat_events(
    gateway: Gateway,
    repo: ScopeEditRepository,
    prep_id: uuid.UUID,
    text: str,
    facts: EditFacts,
    call_context: AICallContext | None = None,
) -> AsyncIterator[tuple[str, BaseModel]]:
    """§2.1 items 3-9, after the checks that answer with JSON (§2.1 items 1-2).

    ``call_context`` is entered here, inside the generator, because the call runs while the SSE
    response is sent (app/ai/call_context.py) · AI-04, AC-37."""
    turns = get_settings().learning.session.context_recent_turns
    keys = keys_of(facts.topics, facts.skills)
    try:
        history = await run_in_threadpool(repo.recent_messages, prep_id, turns)
    except DbUnavailableError:
        history = []  # the edit still works without what was said before
    conversation = conversation_text([(_SPEAKER.get(r, r), c) for r, c in history])

    try:
        with call_scope(call_context):
            result = await gateway.call(
                "scope_edit",
                {"topics": topics_text(facts, keys), "conversation": conversation, "message": text},
                ScopeEditResult,
            )
    except Exception:  # provider down, retries used up, schema retry failed (AC-21)
        log.warning("scope_edit failed", exc_info=True)
        yield "error", AI_UNAVAILABLE
        yield "done", DoneEvent()
        return

    plan = _plan(facts, keys, result)
    if isinstance(plan, Refusal):
        said = retry_message(plan)  # never the model's reply (AC-12b)
    else:
        said = result.reply
        if plan.changes:
            try:
                await run_in_threadpool(repo.apply, prep_id, plan)
            except DbUnavailableError:
                yield "error", DB_UNAVAILABLE
                yield "done", DoneEvent()
                return
            except ScopeConflictError:
                # §2.5a item 4: the scope moved while A8 thought · nothing written, no AI reply
                said = retry_message(Refusal("scope_changed"))
            else:
                for topic_id, changes in patches(facts.topics, plan.topics):
                    yield (
                        "scope_patch",
                        ScopePatchEvent(topic_id=topic_id, changes=ScopePatchChanges(**changes)),
                    )

    yield "token", TokenEvent(speaker="tutor", text=said)
    try:
        await run_in_threadpool(repo.add_messages, prep_id, [("user", text), ("tutor", said)])
    except DbUnavailableError:
        log.warning("scope chat history not saved")  # the edit is already in (AC-23)
    yield "done", DoneEvent()


def change_views(rows: list[ChangeRow]) -> list[ScopeChange]:
    """§2.8: rows with a topic, as api.md `ScopeChange`."""
    return [
        ScopeChange(
            id=r.id,
            topic_id=r.topic_id,
            topic_name=r.topic_name,
            op=r.op,
            before=r.before,
            after=r.after,
            reason=r.reason,
            actor=r.actor,
            created_at=r.created_at,
        )
        for r in rows
        if r.topic_id is not None
    ]
