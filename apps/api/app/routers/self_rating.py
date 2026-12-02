"""The learner rates a topic 1..max_stars (specs/features/planner/self-rating-stars.md §2.1, §6 ·
PM-08 proposed). The rating is shown on the card at once and starts BKT of the next counted
attempt; it never changes mastery or readiness by itself (§2.2).
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field, StrictInt

from app.db.errors import DB_DOWN_MESSAGE, DbUnavailableError
from app.db.self_rating import (
    SelfRatingRepository,
    TopicExcludedError,
    TopicNotFoundError,
    get_self_rating_repository,
)
from app.models.base import ApiModel
from app.models.error import ErrorResponse, error_docs, error_response
from app.models.room import ProgressTopic
from app.settings import get_settings

router = APIRouter(tags=["exam_prep"])

# config/learning.yaml self_rating.max_stars, also the SQL check of 0012
_MAX_STARS = get_settings().learning.self_rating.max_stars
EXCLUDED_MESSAGE = "หัวข้อนี้ถูกตัดออกจากขอบเขตแล้ว ให้ดาวไม่ได้"


class SelfRatingRequest(ApiModel):
    # strict: "3" or 2.5 is a 422, not a silent 3 (AC-15)
    stars: StrictInt = Field(ge=1, le=_MAX_STARS)


@router.put(
    "/exam-preps/{prep_id}/topics/{topic_id}/self-rating",
    response_model=ProgressTopic,  # errors return a JSONResponse, so the return type is Any
    responses={
        **error_docs("Invalid path or body", conflict="topic_excluded"),
        503: {"model": ErrorResponse, "description": "db_unavailable, or auth_unavailable"},
    },
)
def put_self_rating(
    prep_id: UUID,
    topic_id: UUID,
    body: SelfRatingRequest,
    repo: Annotated[SelfRatingRepository, Depends(get_self_rating_repository)],
) -> Any:
    """Rate how ready you feel for a topic, 1 (weak) to 5 (strong); the latest rating wins.
    The card shows it until the next counted attempt; readiness % does not move (PM-08)."""
    try:
        return repo.rate(prep_id, topic_id, body.stars)
    except TopicNotFoundError:
        return error_response(404, "not_found", "not found")
    except TopicExcludedError:
        return error_response(409, "topic_excluded", EXCLUDED_MESSAGE)
    except DbUnavailableError:
        return error_response(503, "db_unavailable", DB_DOWN_MESSAGE)
