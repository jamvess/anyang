"""The progress card on request in the middle of a session, on the database
(specs/features/tutor/progress-mid-session.md §2.2-2.6 · TM-11, TM-15, TM-02).

Code decides everything: the card is the one of the opening, in the session's mode, and the
summary is a template filled with its numbers. No AI call, and a pending problem is not touched
(§2.5)."""

import logging
from collections.abc import AsyncIterator, Sequence
from datetime import date

from starlette.concurrency import run_in_threadpool

from app.auth import AuthContext
from app.db.errors import DbUnavailableError
from app.db.planner import PlannerRepository
from app.db.room import RoomRepository, SessionRecord
from app.db.room_problems import ProblemRepository
from app.domain.exam_prep import days_left
from app.domain.progress_request import progress_summary
from app.domain.room import TopicFacts
from app.models.room import DoneEvent, ProgressCardEvent, TokenEvent
from app.request_context import get_request_id
from app.services import room_stages
from app.services.room_db import _save_tutor
from app.services.room_problems import _card, session_mode
from app.services.tutor_turn import Event
from app.settings import get_settings

log = logging.getLogger(__name__)


async def progress_events(
    repo: RoomRepository,
    problems: ProblemRepository,
    planner: PlannerRepository | None,
    auth: AuthContext,
    session: SessionRecord,
    topics: Sequence[TopicFacts] | None,
    *,
    pending: bool,
    today: date,
) -> AsyncIterator[Event]:
    """§2.4: progress_card → token (the summary) → done, the card and the summary saved after
    the user's message. ``topics`` is None when they could not be read: no card, the
    unavailable line instead (§2.6)."""
    texts = get_settings().messages.room
    card = await _read_card(repo, problems, planner, session, topics, today)
    if card is None:
        text = texts.progress_unavailable
    else:
        await _save_card(repo, auth, session, card)
        yield "progress_card", card
        text = progress_summary(
            days_left=card.days_left,
            passed=card.passed,
            total=card.total,
            readiness=card.readiness,
            pending=pending,
            texts=texts,
        )
    yield "token", TokenEvent(speaker="tutor", text=text)
    ids = await _save_tutor(repo, auth, session, text)
    yield "done", DoneEvent(message_ids=ids)


async def _read_card(
    repo: RoomRepository,
    problems: ProblemRepository,
    planner: PlannerRepository | None,
    session: SessionRecord,
    topics: Sequence[TopicFacts] | None,
    today: date,
) -> ProgressCardEvent | None:
    """§2.2: the card of the opening (`_card`) in the session's mode, with the coverage as the
    planner reads it; None when the prep, the topics or the progress cannot be read."""
    if topics is None:
        return None
    prep_id = session.exam_prep_id
    try:
        prep = await run_in_threadpool(repo.get_prep, prep_id)
        progress = await run_in_threadpool(problems.list_progress, prep_id)
    except DbUnavailableError as error:
        log.warning("progress card not read (request_id=%s): %s", get_request_id(), error)
        return None
    if prep is None:
        log.warning("progress card not read (request_id=%s): no prep", get_request_id())
        return None
    cfg = get_settings().learning
    mode = await session_mode(planner, prep_id, session.id)
    covered = await room_stages.covered_topics(problems, progress, cfg)
    card, _ = _card(list(topics), progress, days_left(prep.exam_date, today=today), mode, covered)
    return card


async def _save_card(
    repo: RoomRepository, auth: AuthContext, session: SessionRecord, card: ProgressCardEvent
) -> None:
    """§2.2 item 5: one `card` row with the payload as sent; its id is not in
    `done.message_ids`. A failure is logged and the stream goes on: the card is on screen."""
    try:
        await run_in_threadpool(
            lambda: repo.add_message(
                tenant_id=auth.tenant_id,
                session_id=session.id,
                role="card",
                content=None,
                input_mode=None,
                card=card.model_dump(mode="json"),
            )
        )
    except DbUnavailableError:
        log.warning(
            "progress card not saved (request_id=%s, session_id=%s)", get_request_id(), session.id
        )
