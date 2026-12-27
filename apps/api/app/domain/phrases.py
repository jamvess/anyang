"""Whether a chat message contains one of a list of phrases from config: the rule of
progress-mid-session.md §2.1 item 3, shared with the distress phrases (intent-router.md §2.2
item 1). Pure functions."""

import re
from collections.abc import Sequence

# Whitespace and the zero-width characters Thai keyboards put between words.
_GAPS = re.compile(r"[\s\u200b\u200c\u200d\u2060\ufeff]+")


def _normal(text: str, gap: str = "") -> str:
    return _GAPS.sub(gap, text).casefold().strip()


def _contains(message: str, spaced: str, phrase: str) -> bool:
    """A Thai phrase anywhere in the text without spaces (Thai has no spaces between words); a
    Latin phrase only as whole words, so "progression" is not "progress" (self-review #206)."""
    if phrase.isascii():
        words = re.escape(_normal(phrase, " "))
        return re.search(rf"(?<![a-z0-9]){words}(?![a-z0-9])", spaced) is not None
    return _normal(phrase) in message


def has_phrase(text: str, phrases: Sequence[str]) -> bool:
    """The message contains one of the phrases, ignoring case, spaces and zero-width
    characters."""
    message, spaced = _normal(text), _normal(text, " ")
    return any(_normal(p) and _contains(message, spaced, p) for p in phrases)
