"""The user's profile: the name a prompt may use and how far setup got
(specs/features/platform/display-name.md §2.2, §2.5 · UM-08). Pure: no I/O.
"""

from typing import Any, Literal

from pydantic import TypeAdapter, ValidationError

from app.models.persona import PersonaText

SetupStep = Literal["crew", "profile", "done"]

_PERSONA_TEXT = TypeAdapter(PersonaText)


def valid_nickname(value: str) -> str | None:
    """`value` trimmed if it passes the rules of PersonaText (whitelist, cap in code points),
    else None. A blank value is None too."""
    try:
        name = _PERSONA_TEXT.validate_python(value)
    except ValidationError:
        return None
    return name or None


def prompt_persona_text(value: Any) -> str | None:
    """A text of the persona params a prompt may use (`name`, `self_pronoun`, `call_user`…),
    checked again whatever the database holds (ai-orchestration §2.7 item 5): RLS lets users
    insert their own row without PUT. None = the prompt does not get it."""
    return valid_nickname(value) if isinstance(value, str) else None


def prompt_user_name(nickname: str | None) -> str | None:
    """The nickname a prompt may use, checked again whatever the database holds (ai-orchestration
    §2.7 ข้อ 5): `handle_new_user` copies the Google name without the rules of PATCH. None =
    the prompt gets no name."""
    return None if nickname is None else valid_nickname(nickname)


def setup_step(
    *, has_tutor_profile: bool, has_buddy_profile: bool, education_level: str | None
) -> SetupStep:
    """api.md `Profile.setup_step`: crew without a tutor or a buddy profile, then profile while
    education_level is null, else done (UC-01 E6)."""
    if not (has_tutor_profile and has_buddy_profile):
        return "crew"
    if education_level is None:
        return "profile"
    return "done"
