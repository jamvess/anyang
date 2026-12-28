"""What code takes out of the tutor's words before they are shown
(specs/features/tutor/tutor-persona-prompts.md §2.5 · UM-03). Pure: no I/O.

The prompts forbid both, but a model still slips now and then: the endings ครับ, ค่ะ, คะ and จ้ะ
(the persona has no gender) and emoji beyond the tutor's setting. Thai has no spaces between
words, so an ending is found by its letters. Math never comes here: it goes around (``skip``).
"""

import re
from collections.abc import Iterable, Mapping

_THAI = "[\u0e01-\u0e3a\u0e40-\u0e4e]"
# คะ is also inside other words: แคะ โยคะ คะแนน คะนอง คะน้า คะมำ คะยั้นคะยอ คะคาน คะนิ้ง คะนึง, and
# คะเน, but not in "นะคะเนื่องจาก", "นะคะเน้น", "นะคะเนี่ย".
_OTHER_WORD = "แนน|นอง|น้า|มำ|ยั้|คาน|นิ้|นึง|เน(?![\u0e34-\u0e37\u0e47-\u0e4aอ])"
_ENDING = f"ครับ|ค่ะ|จ้ะ|(?<![เแโ])(?<!โย)(?<!ยั้น)คะ(?!{_OTHER_WORD})"
_LOOK_BACK = 4  # letters before คะ that _ENDING reads

# ✓ ✗ ★ ☆ and → are signs of the text, not emoji. A flag, a joined emoji (a person at work) and one
# with a skin tone count as one.
_FLAG = "[\U0001f1e6-\U0001f1ff]"
_TEXT_SIGN = "[©®™\u2190-\u21ff\u25a0-\u25ff\u2934\u2935]"  # an emoji only with \ufe0f after it
_SIGN = (
    "(?:[\U0001f300-\U0001faff\u203c\u2049\u231a\u231b\u23cf\u23e9-\u23fa"
    "\u2600-\u2604\u2607-\u2712\u2714-\u2716\u2718-\u27bf\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55]"
    f"|{_TEXT_SIGN}\ufe0f)[\ufe0f\U0001f3fb-\U0001f3ff]*"
)
_EMOJI = f"{_FLAG}{{1,2}}|{_SIGN}(?:\u200d{_SIGN})*"
EMOJI = re.compile(_EMOJI)
_KEYCAP = "(?P<key>[0-9#*])\ufe0f?\u20e3"  # 1️⃣ becomes 1: the number may be a step

# The end of the text that the next chunk may still change: part of an ending, คะ until three more
# letters tell which word it is, or a sign that may become (or go on as) an emoji.
_UNDECIDED = re.compile(
    f"(?:ค|คร|ครั|ค่|คะ{_THAI}{{0,2}}|จ|จ้|[0-9#*]\ufe0f?|{_TEXT_SIGN}|(?:{_EMOJI})\u200d?)\\Z"
)
_NAMES = ("tutor_name", "self_pronoun", "call_user", "user_name")


def emoji_allowed(inputs: Mapping[str, str]) -> bool:
    """The emoji setting in the prompt's `tutor_style` (``describe_style``, written by code).
    Without a persona there is none, as the prompt says."""
    return "emoji: on" in inputs.get("tutor_style", "").splitlines()


def names_in(inputs: Mapping[str, str]) -> list[str]:
    """The names the user chose, which are said as they are (§2.5 item 6)."""
    return [inputs[name] for name in _NAMES if name in inputs]


class TutorWords:
    """One reply, chunk by chunk: ``feed`` gives what can be shown now, ``flush`` the rest."""

    def __init__(self, emoji: bool, names: Iterable[str] = ()) -> None:
        self._emoji_left = 1 if emoji else 0
        self._names = [name for name in names if re.search(_ENDING, name)]
        kept = "|".join(re.escape(name) for name in sorted(self._names, key=len, reverse=True))
        self._found = re.compile(
            f"(?P<name>{kept or '(?!)'})|(?P<ending>{_ENDING})|{_KEYCAP}|(?P<emoji>{_EMOJI})"
        )
        self._before = ""  # the last letters that went through, as the model wrote them
        self._held = ""

    def feed(self, chunk: str) -> str:
        text = self._held + chunk
        undecided = _UNDECIDED.search(text)
        cut = min([undecided.start() if undecided else len(text), *self._begun_names(text)])
        self._held = text[cut:]
        return self._clean(text[:cut])

    def flush(self) -> str:
        text, self._held = self._held, ""
        return self._clean(text)

    def skip(self, math: str) -> None:
        """``math`` was shown as it is, after ``flush``."""
        self._before = math[-_LOOK_BACK:]

    def _begun_names(self, text: str) -> list[int]:
        """Where a name starts that the next chunk may finish."""
        return [
            len(text) - size
            for name in self._names
            for size in range(1, len(name))
            if text.endswith(name[:size])
        ]

    def _clean(self, text: str) -> str:
        whole, shown, at = self._before + text, [], len(self._before)
        for found in self._found.finditer(whole, at):  # still looks back before `at`
            shown += [whole[at : found.start()], self._instead(found)]
            at = found.end()
        shown.append(whole[at:])
        self._before = whole[-_LOOK_BACK:]
        return "".join(shown)

    def _instead(self, found: re.Match[str]) -> str:
        if found["name"]:
            return found.group()
        if found["key"]:
            return found["key"]
        if found["emoji"] and self._emoji_left:
            self._emoji_left -= 1
            return found.group()
        # `$x$ครับ$y$` must not become `$x$$y$`, nor `\` escape the next `$`.
        return " " if found.string[: found.start()].endswith(("$", "\\")) else ""
