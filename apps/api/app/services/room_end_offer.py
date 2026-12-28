"""The tutor's offer to end the session, in the room on the database
(specs/features/tutor/session-end-offer.md · TM-12).

Reads the facts of the session with the user's JWT; app/domain/end_offer.py decides and
config/messages.yaml has the words (`room.end_offer_*`), so there is no AI call. A failure to
read gives no offer and the turn goes on (§2.7)."""

import asyncio
import logging
from datetime import datetime

from starlette.concurrency import run_in_threadpool

from app.db.errors import DbUnavailableError
from app.db.planner import PlannerRepository
from app.db.room import RoomRepository, SessionRecord
from app.db.room_problems import ProblemRepository
from app.domain.end_offer import EndReason, end_offer, studied_minutes
from app.domain.exam_prep import bangkok_today, days_left
from app.request_context import get_request_id
from app.services import room_stages
from app.services.room_problems import _card, session_mode, usable_topics
from app.settings import RoomTextsConfig, get_settings

log = logging.getLogger(__name__)


def offer_texts(texts: RoomTextsConfig) -> dict[EndReason, str]:
    """§2.5. The settings check that no two are the same: a saved offer is known by its text
    (§2.4 item 2)."""
    return {
        "goal": texts.end_offer_goal,
        "time": texts.end_offer_time,
        "ready": texts.end_offer_ready,
    }


async def offer_to_end(
    repo: RoomRepository,
    problems: ProblemRepository,
    planner: PlannerRepository | None,
    session: SessionRecord,
    now: datetime,
    *,
    topic_passed_now: bool,
) -> str | None:
    """The text of the offer after a problem has ended, or None."""
    settings = get_settings()
    cfg = settings.learning
    prep_id = session.exam_prep_id
    try:
        prep, found, progress, messages = await asyncio.gather(
            run_in_threadpool(repo.get_prep, prep_id),
            run_in_threadpool(problems.list_topics, prep_id),
            run_in_threadpool(problems.list_progress, prep_id),
            run_in_threadpool(repo.list_messages, session.id),
        )
    except DbUnavailableError as error:
        log.warning(
            "end offer not decided (request_id=%s, session_id=%s): %s",
            get_request_id(),
            session.id,
            error,
        )
        return None
    if prep is None:
        return None
    today = bangkok_today(now)
    topics = usable_topics(found)
    mode = await session_mode(planner, prep_id, session.id)
    covered = await room_stages.covered_topics(problems, progress, cfg)
    # The levels of the progress card (§2.2). A topic the planner never picks (importance 0)
    # can never pass, so it does not hold "ready" back.
    _, levels = _card(topics, progress, days_left(prep.exam_date, today=today), mode, covered)
    counted = [levels[t.id] for t in topics if (t.importance or 0) >= 1]
    texts = offer_texts(settings.messages.room)
    said = {
        m.content for m in messages if m.role == "tutor" and bangkok_today(m.created_at) == today
    }
    reason = end_offer(
        passed=counted.count("passed"),
        total=len(counted),
        studied=studied_minutes(
            [session.started_at, *(m.created_at for m in messages)],
            now,
            cfg.session.idle_minutes_to_end,
        ),
        limit=prep.daily_minutes or cfg.planner.default_session_minutes,
        topic_passed_now=topic_passed_now,
        offered={reason for reason, text in texts.items() if text in said},
    )
    return texts[reason] if reason else None
