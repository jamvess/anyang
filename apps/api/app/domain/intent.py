"""The intent of a typed message that code can tell without a model
(specs/features/tutor/intent-router.md §2.2 item 1 · SA-09). Pure: the phrases come from
config/messages.yaml (`room.distress_phrases`)."""

from collections.abc import Sequence
from typing import Literal

from app.domain.phrases import has_phrase

# What `route_intent` returns (§3); `other` keeps the room's older paths (§2.2 item 4).
Intent = Literal["distress", "emotion", "off_topic", "other"]
# The intents saved on the user's message (§2.5); `other` is saved as null.
SAVED_INTENTS: frozenset[str] = frozenset({"distress", "emotion", "off_topic"})


def shows_distress(text: str, phrases: Sequence[str]) -> bool:
    """§2.2 item 1: one of the distress phrases, matched like a progress request."""
    return has_phrase(text, phrases)
