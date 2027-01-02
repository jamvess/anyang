"""The intent of a typed message that code can tell without a model
(specs/features/tutor/intent-router.md §2.2 item 1 · SA-09). Pure: the phrases come from
config/messages.yaml (`room.distress_phrases`)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.domain.phrases import has_phrase
from app.domain.room import TopicFacts

# What `route_intent` returns (§3); `other` keeps the room's older paths (§2.2 item 4).
Intent = Literal["distress", "emotion", "off_topic", "off_scope", "other"]
# The intents saved on the user's message (§2.5); `other` is saved as null.
SAVED_INTENTS: frozenset[str] = frozenset({"distress", "emotion", "off_topic", "off_scope"})

NO_TOPICS = "none"  # the prompts' word for "nothing"


@dataclass(frozen=True)
class Scope:
    """The topic names of the exam prep as `route_intent` reads them, one per line
    (off-scope-question.md §2.1); `none` when there are none or they could not be read."""

    topics: str = NO_TOPICS
    excluded: str = NO_TOPICS
    # The rows the names come from, so a turn reads them once (sheet-method.md §2.1 item 3).
    facts: tuple[TopicFacts, ...] = ()


UNKNOWN_SCOPE = Scope()


def shows_distress(text: str, phrases: Sequence[str]) -> bool:
    """§2.2 item 1: one of the distress phrases, matched like a progress request."""
    return has_phrase(text, phrases)
