"""What the room remembers per session between requests (photo-check-in-room.md §2.4).

The pending problem (what a photo answers) and the handwriting preview waiting to be
confirmed. Proposal pending Junior (spec §10 item 5): the default keeps both in the memory of
the process, like the rate limiter (gateway-guards.md §2.1), so it holds for one Cloud Run
instance only and is used only once an ``ImageStore`` exists. The real one reads and writes
``problems`` and ``messages``.

Every key is ``room_key(tenant_id, session_id)``: a session id alone is not enough, because
no table says yet which tenant owns a session (SA-06).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Protocol
from uuid import UUID

from fastapi import Depends

from app.domain.checker import CheckResult, ErrorType
from app.domain.intent import UNKNOWN_SCOPE, Scope
from app.domain.room import recent_turns
from app.models.room import ProblemEvent, ProgressCardEvent, TokenEvent
from app.services.checker import CheckProblem
from app.services.dev_uploads import get_local_mode


@dataclass(frozen=True)
class PendingProblem:
    """``text_latex``, ``difficulty`` and ``purpose`` are what the problem card shows;
    ``topic_id`` is the topic whose mastery an answer updates (demo-room.md §2 D)."""

    problem_id: str
    problem: CheckProblem
    text_latex: str = ""
    difficulty: int = 1
    topic_id: str | None = None
    purpose: str = "practice"  # problems.purpose; the demo's problems are practice


@dataclass(frozen=True)
class PendingPreview:
    """The lines of the last ocr_preview, and the problem the photo answered (spec §2.2 item 4:
    a confirm is checked against this problem even if another one is pending by then)."""

    pending: PendingProblem
    lines: tuple[str, ...]


@dataclass(frozen=True)
class LadderProgress:
    """Where the pending problem is on the hint ladder (demo-room.md §2 K item 9): wrong
    answers so far, and the working steps of the right steps sent before (``continue``)."""

    wrong_before: int = 0
    steps_before: int = 0


# Problem p1 of session_start.sse with its reference kept on the server (spec §3, §10 item 8):
# the problem event never carries the reference. Pending for every session, and still pending
# after it is checked, until the planner gives the next problem (§10 item 4).
STUB_PROBLEM = PendingProblem(
    problem_id="p1",
    problem=CheckProblem(
        text="แยกตัวประกอบ $x^2 - 49$",
        reference_answer="(x-7)(x+7)",
        answer_format="factored",
        solution_steps=[],
    ),
    text_latex="x^2 - 49",
)


def room_key(tenant_id: str, session_id: str) -> str:
    return f"{tenant_id}/{session_id}"


# Speakers of the remembered conversation (demo-room.md §2 E item 2).
STUDENT = "นักเรียน"
TUTOR = "ติวเตอร์"
# tutor_reply input when nothing is remembered (the prompt's default).
NO_CONVERSATION = "none"


def conversation_text(lines: list[tuple[str, str]]) -> str:
    """One `{role}: {text}` line each, oldest first. Every `<` becomes `&lt;`, so a stored
    message can never close the block or forge a turn (prompts/README.md rule 5)."""
    if not lines:
        return NO_CONVERSATION
    return "\n".join(f"{role}: {text.replace('<', '&lt;')}" for role, text in lines)


# Lines the server writes for the tutor's memory, not for the screen (room-answers-db.md §2.2
# item 6): saved in `messages` with role `system`, which the room never shows. The first two
# are the student's side of the conversation.
STUDENT_NOTES = ("(ยืนยันคำตอบ)", "(ส่งรูปวิธีทำ)")
TUTOR_NOTES = ("(ผลตรวจ)", "(โจทย์)")


# How a buddy line reads in the tutor's conversation (buddy-room.md §2.5 item 3).
BUDDY_PREFIX = "(buddy) "


def speaker_of(role: str, text: str) -> str | None:
    """Who said a saved `messages` line (§2.2 item 7); None leaves it out of the
    conversation (card lines). A buddy line is on the tutor's side, marked (buddy-room.md
    §2.5 item 3)."""
    if role == "user":
        return STUDENT
    if role in ("tutor", "buddy"):
        return TUTOR
    if role == "system":
        return STUDENT if text.startswith(STUDENT_NOTES) else TUTOR
    return None


def saved_conversation(rows: Iterable[tuple[str, str | None]], turns: int) -> list[tuple[str, str]]:
    """The last ``turns`` turns of saved `(role, content)` rows as `(speaker, text)`, oldest
    first. Every turn starts at a line of the student's side (room-sessions-db.md §2.7 item 3)."""
    lines = []
    for role, text in rows:
        speaker = speaker_of(role, text) if text is not None else None
        if speaker is not None and text is not None:
            said = BUDDY_PREFIX + text if role == "buddy" else text
            lines.append(("user" if speaker == STUDENT else "tutor", said))
    return [(STUDENT if r == "user" else TUTOR, t) for r, t in recent_turns(lines, turns)]


@dataclass(frozen=True)
class BuddyLines:
    """The buddy's scene as sent (buddy-room.md §2.4 item 3) and the ids of the messages
    saved for it, for `done.message_ids` (§2.5 item 1)."""

    tokens: tuple[TokenEvent, ...]
    message_ids: tuple[UUID, ...]


class RoomState(Protocol):
    async def pending_problem(self, key: str) -> PendingProblem | None: ...

    async def set_preview(self, key: str, preview: PendingPreview) -> None:
        """A new photo replaces the old preview (api.md v1.7)."""
        ...

    async def take_preview(self, key: str) -> PendingPreview | None:
        """Remove and return the preview in one step, so two confirms sent together cannot
        both check it (one confirm per preview, spec §2.2 item 5)."""
        ...

    async def restore_preview(self, key: str, preview: PendingPreview) -> None:
        """Put a taken preview back when its confirm did not get a verdict, unless a newer
        photo has set one meanwhile (the newer one wins)."""
        ...

    # Hooks of the local demo (demo-room.md §2 B, D); the default state does nothing.

    async def start_session(self, key: str) -> None: ...

    async def record_check(
        self,
        key: str,
        pending: PendingProblem,
        is_correct: bool,
        independent: bool = True,
        error_type: ErrorType | None = None,
    ) -> None:
        """Count the attempt (BKT) when ``pending`` is still the pending problem; ``error_type``
        is the checker's (`no_answer` for a give-up), for the stage machine (stage-room.md
        §2.4 item 1)."""
        ...

    async def record_answer(
        self,
        key: str,
        pending: PendingProblem,
        lines: list[str],
        result: CheckResult,
        independent: bool,
    ) -> None:
        """Save one answer that got a verdict (room-answers-db.md §2.3 · PM-01): the database
        state writes an `attempts` row; the demo states keep none."""
        ...

    async def ladder(self, key: str, pending: PendingProblem) -> LadderProgress | None:
        """The hint ladder of ``pending`` (demo-room.md §2 K), or None when this state has no
        ladder: then every finished answer gets the solution, as AM-07 says today."""
        ...

    async def steps_before(self, key: str, pending: PendingProblem) -> int | None:
        """The right working steps sent before for ``pending``, also in a state with no ladder:
        an equation still goes on there (demo-room.md §2 K item 2). None when it is no longer
        the pending problem (a stale photo preview): nothing may move (§2 K item 9)."""
        ...

    async def note_try(
        self, key: str, pending: PendingProblem, *, wrong: bool = False, steps: int = 0
    ) -> None:
        """One more wrong answer, or ``steps`` more right working steps, for ``pending`` while
        it is still the pending problem. The next problem starts the ladder over."""
        ...

    async def progress_card(self, key: str) -> ProgressCardEvent | None:
        """The card from real mastery, or None when this state keeps none."""
        ...

    async def next_problem(self, key: str, answered: PendingProblem) -> PendingProblem | None:
        """After ``answered`` was checked, make the next problem the pending one and return it;
        None keeps the same one. An answer to a problem that is no longer pending (a stale
        photo preview) moves nothing (self-review PR #115)."""
        ...

    async def remember(
        self, key: str, role: str, text: str, intent: str | None = None
    ) -> UUID | None:
        """Keep one line of the conversation (demo-room.md §2 E); written by the server only.
        ``intent`` goes with the student's own message (intent-router.md §2.5). The id of the
        saved message, for `done.message_ids`; None when this state saves none."""
        ...

    async def conversation(self, key: str) -> list[tuple[str, str]]:
        """The recent turns, oldest first; empty when this state keeps none."""
        ...

    async def set_intent(self, key: str, message_id: UUID | None, intent: str) -> None:
        """The router's intent of the student's message saved by `remember`
        (intent-router.md §2.5); the states without a database keep none."""
        ...

    async def remember_card(self, key: str, card: ProblemEvent) -> None:
        """Keep the problem card as sent, for the chat history (problem-card-history.md §6);
        the states without a database keep none (§6 item 5)."""
        ...

    async def buddy_scene(
        self, key: str, answered: PendingProblem, explanation: str
    ) -> BuddyLines | None:
        """The buddy's scene after the explanation of an answer that ended ``answered``, saved
        (buddy-room.md §2); None when the buddy stays quiet. The demo states have no buddy."""
        ...

    async def end_offer(self, key: str, answered: PendingProblem) -> str | None:
        """What the tutor says to offer the end of the session after ``answered`` has ended
        (session-end-offer.md §2 · TM-12); None for no offer. The demo states never offer."""
        ...

    async def tutor_voice(self, key: str) -> dict[str, str]:
        """The persona inputs of the tutor's prompts (tutor-persona-prompts.md §2.2, §2.3), read
        for each turn. Empty when this state has no profile: the prompt's default applies."""
        ...

    async def scope(self, key: str) -> Scope:
        """The topic names `route_intent` compares a message with (off-scope-question.md §2.1).
        The demo states do not route."""
        ...

    async def sheet(
        self, key: str, topic_id: str | None, scope: Scope | None = None
    ) -> dict[str, str]:
        """The sheet's inputs of the tutor's prompts for this topic (sheet-method.md §2.1).
        ``scope``: what this turn has read already. Empty when this state has no sheets: the
        prompt's defaults apply."""
        ...


class InMemoryRoomState:
    def __init__(self) -> None:
        self._previews: dict[str, PendingPreview] = {}

    async def pending_problem(self, key: str) -> PendingProblem | None:
        return STUB_PROBLEM

    async def set_preview(self, key: str, preview: PendingPreview) -> None:
        self._previews[key] = preview

    async def take_preview(self, key: str) -> PendingPreview | None:
        return self._previews.pop(key, None)  # no await in between: one step on the loop

    async def restore_preview(self, key: str, preview: PendingPreview) -> None:
        self._previews.setdefault(key, preview)

    async def start_session(self, key: str) -> None:
        self._previews.pop(key, None)

    async def record_check(
        self,
        key: str,
        pending: PendingProblem,
        is_correct: bool,
        independent: bool = True,
        error_type: ErrorType | None = None,
    ) -> None:
        return None

    async def record_answer(
        self,
        key: str,
        pending: PendingProblem,
        lines: list[str],
        result: CheckResult,
        independent: bool,
    ) -> None:
        return None

    async def ladder(self, key: str, pending: PendingProblem) -> LadderProgress | None:
        return None

    async def steps_before(self, key: str, pending: PendingProblem) -> int | None:
        return 0

    async def note_try(
        self, key: str, pending: PendingProblem, *, wrong: bool = False, steps: int = 0
    ) -> None:
        return None

    async def progress_card(self, key: str) -> ProgressCardEvent | None:
        return None

    async def next_problem(self, key: str, answered: PendingProblem) -> PendingProblem | None:
        return None  # p1 stays pending (photo-check-in-room.md §10 item 4)

    async def remember(
        self, key: str, role: str, text: str, intent: str | None = None
    ) -> UUID | None:
        return None

    async def conversation(self, key: str) -> list[tuple[str, str]]:
        return []

    async def set_intent(self, key: str, message_id: UUID | None, intent: str) -> None:
        return None

    async def remember_card(self, key: str, card: ProblemEvent) -> None:
        return None

    async def buddy_scene(
        self, key: str, answered: PendingProblem, explanation: str
    ) -> BuddyLines | None:
        return None

    async def end_offer(self, key: str, answered: PendingProblem) -> str | None:
        return None

    async def tutor_voice(self, key: str) -> dict[str, str]:
        return {}

    async def scope(self, key: str) -> Scope:
        return UNKNOWN_SCOPE

    async def sheet(
        self, key: str, topic_id: str | None, scope: Scope | None = None
    ) -> dict[str, str]:
        return {}


@lru_cache
def _memory_state() -> InMemoryRoomState:
    return InMemoryRoomState()


@lru_cache
def _demo_state() -> RoomState:
    from app.services.demo_room import DemoRoomState  # demo_room builds on this module

    return DemoRoomState()


def get_room_state(local: Annotated[bool, Depends(get_local_mode)]) -> RoomState:
    """FastAPI dependency: the demo state on a local machine (demo-room.md), else the default
    one. Tests replace it with a fresh state."""
    return _demo_state() if local else _memory_state()
