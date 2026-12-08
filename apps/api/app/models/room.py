"""API models of the tutor room (specs/system/api.md "ห้องติว" v1.2, uploads / transcribe /
ocr/confirm v1.7, and "SSE events").

Field names follow api.md, not the database columns: the router maps
`exam_preps.title` to `prep_name`, `profiles.nickname` to `user_name` and so on.
`extracted_text` and `intent` of `messages` stay inside the backend.

Difficulty 1-3 and the problem purposes repeat the check constraints of
`problems` in 0001_init.sql; they are schema rules, not learning-model thresholds.
The same holds for the progress card topics: stars 0-3 (`topics.importance`), level
(`topic_progress.level`, also `levels.show` in config/learning.yaml) and origin
(`topics.origin`). Verdict and error types come from app.domain.checker. Tests keep them in sync.
"""

from datetime import datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    Field,
    StringConstraints,
    model_validator,
)

from app.domain.checker import ErrorType, Verdict
from app.models.base import ApiModel
from app.models.scope import ScopePatchEvent
from app.settings import get_settings

# --- REST ----------------------------------------------------------------------


class Limits(ApiModel):
    """Input limits from config/ai.yaml → guards. 1 MB = 1,048,576 bytes."""

    max_message_chars: int
    max_image_mb: int


class Message(ApiModel):
    id: str
    role: Literal["user", "tutor", "buddy", "card", "system"]
    content: str | None
    card: dict[str, Any] | None
    input_mode: Literal["text", "voice", "image"] | None
    attachment_path: str | None
    attachment_name: str | None  # display only, never part of the Storage path
    created_at: datetime


class Room(ApiModel):
    """Response of GET /sessions/{id}."""

    session_id: UUID
    prep_name: str
    days_left: int
    user_name: str
    tutor_name: str
    buddy_name: str | None
    limits: Limits
    messages: list[Message]


class ActiveSession(ApiModel):
    """Response of GET /exam-preps/{id}/sessions/active."""

    session_id: UUID


class SendMessageRequest(ApiModel):
    """Body of POST /sessions/{id}/messages: `text`, `image_path` or both. With both, `text` is
    the photo's caption (api.md "รอตัดสิน (PR #35)" item 1): the tutor sees it, the checker does
    not."""

    text: str | None = None
    image_path: str | None = None

    @model_validator(mode="after")
    def _text_or_image(self) -> Self:
        if self.text is None and self.image_path is None:
            raise ValueError("send text, image_path or both")
        if self.text is not None and not self.text.strip():
            # Blank text is no message: never a billed tutor_reply call (tutor-reply-stream AC-21).
            raise ValueError("text is empty")
        if self.image_path is not None and not self.image_path.strip():
            # A blank path would turn the text next to it into a photo's caption.
            raise ValueError("image_path is empty")
        return self


class UploadRequest(ApiModel):
    """Body of POST /sessions/{id}/uploads (api.md v1.7). The router checks `content_type`
    against UPLOAD_CONTENT_TYPES and the image size against config/ai.yaml → guards."""

    kind: Literal["image", "audio"]
    content_type: str
    file_name: str = Field(min_length=1)  # display only (messages.attachment_name), never a path
    size_bytes: int = Field(ge=1)


# File types each kind accepts (api.md v1.7). audio/mp4 is what Safari on iOS records.
UPLOAD_CONTENT_TYPES: dict[str, frozenset[str]] = {
    "image": frozenset({"image/jpeg", "image/png", "image/webp", "image/heic"}),
    "audio": frozenset({"audio/webm", "audio/ogg", "audio/mp4"}),
}


BYTES_PER_MB = 1_048_576  # api.md: 1 MB = 1,048,576 bytes, for every size limit in guards


def bare_content_type(content_type: str) -> str:
    """`audio/webm;codecs=opus` → `audio/webm`: browsers add codec parameters to MediaRecorder
    types and may use upper case (voice-input.md OQ 8). Material uploads use the same rule
    (api.md v1.10)."""
    return content_type.split(";", 1)[0].strip().lower()


class UploadTicket(ApiModel):
    """Response of POST /sessions/{id}/uploads: PUT the file to `upload_url`, then send `path`."""

    upload_url: str
    path: str


class TranscribeRequest(ApiModel):
    audio_path: str


class Transcript(ApiModel):
    """Response of POST /sessions/{id}/transcribe. Goes into the input box, never sent (TM-07)."""

    text: str


class TtsAudio(ApiModel):
    """Response of GET /messages/{id}/tts: a signed URL of the cached audio (TM-09)."""

    audio_url: str


class OcrConfirmRequest(ApiModel):
    """Body of POST /sessions/{id}/ocr/confirm: every line in order, as many as the preview."""

    # A blank line cancels an edit on the card (ocr-confirm-card OQ 2), so none arrive here.
    lines: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]] = Field(
        min_length=1
    )


# --- SSE event payloads ----------------------------------------------------------


class SessionEvent(ApiModel):
    session_id: UUID


class TokenEvent(ApiModel):
    speaker: Literal["tutor", "buddy"]
    text: str


# config/learning.yaml self_rating.max_stars: the top of the card's mastery stars
_MAX_STARS = get_settings().learning.self_rating.max_stars


class ProgressTopic(ApiModel):
    """One row of progress_card.topics (api.md · self-rating-stars.md §2.5).

    `mastery_stars` is how well the learner knows the topic (1..max_stars); `importance` is
    topics.importance 0-3 (shown as a colour), never null: topics whose importance is not
    computed yet are left out. There is no `stars`, so an old client fails loudly.
    """

    id: str
    name: str
    mastery_stars: int = Field(ge=1, le=_MAX_STARS)
    importance: int = Field(ge=0, le=3)
    level: Literal["not_started", "weak", "developing", "passed"]
    review_due: bool
    origin: Literal["doc", "user"]


class ProgressCardEvent(ApiModel):
    days_left: int
    passed: int
    total: int
    readiness: float
    # self-assessed readiness from the learner's ratings (self-rating-stars.md §2.4); null =
    # no topic rated yet. Default None so cards built before it (reviewed contract tests) stay
    # valid; the API always sends the key.
    self_readiness: float | None = None
    topics: list[ProgressTopic]


class ProblemEvent(ApiModel):
    """No reference answer: extra fields are rejected."""

    problem_id: str
    text_latex: str
    difficulty: int = Field(ge=1, le=3)
    purpose: Literal["probe", "verify", "practice", "review"]


class BuddyEvent(ApiModel):
    text: str


class DoneEvent(ApiModel):
    """Last event of every stream. In the room on the database, `message_ids` are the ids of
    the tutor and buddy messages this stream saved, in stream order (api.md "SSE events" ·
    room-sessions-db.md). Streams that save nothing (stub, demo) leave it out, so they still
    send `{}`."""

    # exclude_if, not a wrap model_serializer: a wrap serializer hides the field from the
    # OpenAPI schema, so the web's generated DoneEvent type lost message_ids.
    message_ids: list[UUID] | None = Field(default=None, exclude_if=lambda ids: ids is None)


class ErrorEvent(ApiModel):
    code: str
    message: str


# 1-2 lines that are not blank (api.md v1.9 รอตัดสิน 6): the event and the AI output share
# it, so a change cannot let the output pass and the event fail (self-review PR #136).
SummaryLines = Annotated[
    list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]],
    Field(min_length=1, max_length=2),
]


class SessionEndEvent(ApiModel):
    """End-of-session summary (PM-05 · api.md v1.9), saved at tutor_sessions.summary."""

    summary_lines: SummaryLines


class OcrLine(ApiModel):
    latex: str  # plain LaTeX without $ delimiters, like problem.text_latex
    confidence: float = Field(ge=0, le=1)


class OcrPreviewEvent(ApiModel):
    """An unreadable photo is a tutor token instead, so lines is never empty (AM-02)."""

    lines: list[OcrLine] = Field(min_length=1)


class VerdictEvent(ApiModel):
    """Merged checker result (specs/features/check/merge-rules.md)."""

    verdict: Verdict
    first_wrong_line: int | None = Field(ge=1)
    error_type: ErrorType | None

    @model_validator(mode="after")
    def _merge_rules(self) -> Self:
        # merge-rules.md §2: the combinations the checker can produce.
        line, error = self.first_wrong_line, self.error_type
        if self.verdict == "correct":
            ok = line is None and error is None  # rule 3
        elif self.verdict == "incomplete":
            ok = line is None and error == "concept"  # rule 5
        elif error == "no_answer":
            ok = self.verdict == "incorrect" and line is None  # rule 1
        else:
            ok = line is not None and error is not None  # rules 4 and 6
        if not ok:
            raise ValueError(f"{self.verdict} with line {line} and {error} breaks merge-rules.md")
        return self


EVENT_MODELS: dict[str, type[ApiModel]] = {
    "session": SessionEvent,
    "token": TokenEvent,
    "scope_patch": ScopePatchEvent,
    "progress_card": ProgressCardEvent,
    "problem": ProblemEvent,
    "ocr_preview": OcrPreviewEvent,
    "verdict": VerdictEvent,
    "session_end": SessionEndEvent,
    "buddy": BuddyEvent,
    "done": DoneEvent,
    "error": ErrorEvent,
}
