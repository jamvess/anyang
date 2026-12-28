"""Whose voice a room prompt speaks in (specs/features/tutor/tutor-persona-prompts.md §2.1, §2.2 ·
UM-03, UM-05, UM-08). Pure: no I/O.

The style is written by code from enums and numbers. The names were typed by the user, so they are
checked again here whatever the database holds (ai-orchestration §2.7 item 5). The description
never comes this far.
"""

from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from app.domain.persona import describe_style
from app.domain.profile import prompt_persona_text, prompt_user_name
from app.models.persona import TutorParams

# The inputs of tutor_reply v3, explain_check v4 and open_session v4. A caller without a persona
# leaves them out and the prompt's default, "none", applies (§2.2 item 4).
VOICE_INPUTS = ("tutor_style", "tutor_name", "self_pronoun", "call_user", "user_name")
NONE = "none"


def tutor_voice(tutor_params: Any, nickname: str | None, preset: TutorParams) -> dict[str, str]:
    """``tutor_params`` is the raw jsonb of the latest `tutor_profiles` row, None without one.
    A row that is not `TutorParams` keeps only its name, as on the screen; the rest is the
    ``preset``'s (§2.2 item 3)."""
    params, name = preset, None
    try:
        params = TutorParams.model_validate(tutor_params)
    except ValidationError:
        if isinstance(tutor_params, Mapping):
            name = prompt_persona_text(tutor_params.get("name"))
    return {
        "tutor_style": describe_style(params),
        "tutor_name": name or params.name,
        "self_pronoun": params.self_pronoun,
        "call_user": params.call_user,
        "user_name": prompt_user_name(nickname) or NONE,
    }
