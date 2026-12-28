"""What code takes out of the tutor's words before they are shown
(specs/features/tutor/tutor-persona-prompts.md §2.5 · UM-03). Pure: no I/O.

The prompts forbid both, but a model still slips now and then: the endings ครับ, ค่ะ, คะ and จ้ะ
(the persona has no gender) and emoji beyond the tutor's setting. Thai has no spaces between
words, so an ending is found by its letters, not at the end of a word.
"""

import re
from collections.abc import Mapping

_THAI = "[\u0e01-\u0e3a\u0e40-\u0e4e]"
# คะ starts and ends other words: คะแนน คะเน คะนอง คะน้า คะมำ คะยั้นคะยอ คะคาน, and แคะ.
_NOT_AN_ENDING = "แนน|เน|นอง|น้า|มำ|ยั้|ยอ|คาน"
_ENDING = re.compile(f"ครับ|ค่ะ|จ้ะ|(?<![เแโ])คะ(?!{_NOT_AN_ENDING})")

# ✓ ✗ ★ ☆ are signs of the app, not emoji. A flag, a joined emoji (a person at work) and one with
# a skin tone count as one.
_FLAG = "[\U0001f1e6-\U0001f1ff]"
_SIGN = (
    "[\U0001f300-\U0001faff\u2600-\u2604\u2607-\u2712\u2714-\u2716\u2718-\u27bf\u2b50\u2b55]"
    "[\ufe0f\U0001f3fb-\U0001f3ff]*"
)
EMOJI = re.compile(f"{_FLAG}{{1,2}}|{_SIGN}(?:\u200d{_SIGN})*")

# The end of a chunk that the next one may still change: part of an ending, คะ until three more
# letters tell which word it is, or an emoji that may go on.
_UNDECIDED = re.compile(
    f"(?:[เแโ]?(?:ค|คร|ครั|ค่|คะ{_THAI}{{0,2}}|จ|จ้)|[เแโ]|(?:{EMOJI.pattern})\u200d?)\\Z"
)


def emoji_allowed(inputs: Mapping[str, str]) -> bool:
    """The emoji setting in the prompt's `tutor_style` (``describe_style``, written by code).
    Without a persona there is none, as the prompt says."""
    return "emoji: on" in inputs.get("tutor_style", "").splitlines()


class TutorWords:
    """One reply, chunk by chunk: ``feed`` gives what can be shown now, ``flush`` the rest."""

    def __init__(self, emoji: bool) -> None:
        self._emoji_left = 1 if emoji else 0
        self._held = ""

    def feed(self, chunk: str) -> str:
        text = self._held + chunk
        undecided = _UNDECIDED.search(text)
        cut = undecided.start() if undecided else len(text)
        self._held = text[cut:]
        return self._clean(text[:cut])

    def flush(self) -> str:
        text, self._held = self._held, ""
        return self._clean(text)

    def _clean(self, text: str) -> str:
        return EMOJI.sub(self._first_emoji, _ENDING.sub("", text))

    def _first_emoji(self, found: re.Match[str]) -> str:
        if self._emoji_left == 0:
            return ""
        self._emoji_left -= 1
        return found.group()
