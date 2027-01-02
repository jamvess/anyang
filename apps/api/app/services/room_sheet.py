"""What the tutor sees of the course sheet (specs/features/tutor/sheet-method.md §2.1 · SM-11).

The same text `generate_problem` gets: the first chunks of the topic. Empty values mean the
defaults of the prompts: the tutor then says nothing about a sheet.
"""

import logging
from collections.abc import Sequence
from uuid import UUID

from starlette.concurrency import run_in_threadpool

from app.db.errors import DbUnavailableError
from app.db.room_problems import ProblemRepository
from app.domain.room import TopicFacts
from app.request_context import get_request_id
from app.settings import get_settings

log = logging.getLogger(__name__)


async def read_sheet(
    problems: ProblemRepository, topics: Sequence[TopicFacts], topic_id: UUID | None
) -> dict[str, str]:
    """`source_text` and `topic_source` of the topic; ``topics`` are the ones of the exam prep.
    Empty when the topic is not one of them or its text cannot be read (§2.1 items 1, 4)."""
    topic = next((t for t in topics if t.id == topic_id), None)
    if topic is None:
        return {}
    limit = get_settings().learning.session.grounding_chunks
    try:
        chunks = await run_in_threadpool(problems.source_chunks, topic.id, limit)
    except DbUnavailableError:
        log.warning(
            "sheet not read for the tutor (request_id=%s, topic_id=%s)", get_request_id(), topic.id
        )
        return {}
    text = "\n\n".join(chunks)
    if text.strip():
        return {"source_text": text, "topic_source": "sheet"}
    return {"topic_source": "student"} if topic.origin == "user" else {}
