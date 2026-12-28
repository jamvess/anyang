"""API models of personas and profiles (specs/system/api.md v1.12 "Persona และโปรไฟล์").

The shape is a proposal pending Junior (api.md "รอตัดสิน (v1.12 · Junior)"). The params are
ai-orchestration §2.7. They reach the prompt through a template, and so does the nickname (§2.2
context layer 2), so the short texts pass a whitelist of characters and every other param is
strict: an enum or a small range, with no type coercion. `description` is the user's free text:
it is stored in `description_raw` and never reaches a prompt.
"""

from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    StringConstraints,
    TypeAdapter,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.models.base import ApiModel
from app.models.error import USER_MESSAGE
from app.settings import get_settings

# ai-orchestration §2.7 "ผ่าน whitelist ตัวอักษร": Thai consonants, vowels, tone marks and digits
# (no ฿ ๏ ๚ ๛ and no unassigned code points of the block), Latin letters, digits and spaces.
_PERSONA_TEXT = "^[\u0e01-\u0e3a\u0e40-\u0e4e\u0e50-\u0e59A-Za-z0-9 ]+$"

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
# Stripped first, so spaces around a name neither reach the prompt nor use up the limit.
PersonaText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=_PERSONA_TEXT,
        max_length=get_settings().ai.guards.max_persona_text_chars,
    ),
]
OneToThree = Annotated[StrictInt, Field(ge=1, le=3)]
# Google TTS voice names; the allowed list is api.md รอตัดสิน v1.12 ข้อ 5.
VoiceId = Annotated[str, Field(pattern="^th-TH-[A-Za-z0-9-]{1,40}$")]


class _SharedParams(ApiModel):
    name: PersonaText
    self_pronoun: PersonaText
    call_user: PersonaText
    formality: OneToThree
    energy: OneToThree
    strictness: OneToThree
    humor: StrictInt = Field(ge=0, le=2)
    emoji: StrictBool
    voice_id: VoiceId


class TutorParams(_SharedParams):
    explain_style: Literal["step_by_step", "example_first", "concise"]


class BuddyParams(_SharedParams):
    frequency: Literal["low", "med", "high"]
    personality: Literal["curious", "playful", "diligent"]


# --- presets and extract ------------------------------------------------------------


class TutorPreset(ApiModel):
    id: str
    title: str  # e.g. "ใจเย็น"
    sample: str  # a sentence in this voice (UM-03)
    params: TutorParams


class BuddyPreset(ApiModel):
    id: str
    title: str
    sample: str
    params: BuddyParams


class PersonaPresets(ApiModel):
    """Response of GET /personas/presets. "No buddy" is the web's own choice, not a preset."""

    tutors: list[TutorPreset]
    buddies: list[BuddyPreset]


class ExtractPersonaRequest(ApiModel):
    """Body of POST /personas/extract. The endpoint checks the length against
    config/ai.yaml → guards.max_message_chars."""

    kind: Literal["tutor", "buddy"]
    description: NonBlank
    # The preset chosen in S04: what the description does not talk about keeps its values
    # (persona-extract.md §2.2). None → the first preset of the kind.
    base_preset_id: str | None = None


class PersonaExtractResult(ApiModel):
    """Structured output of persona_extract (persona-extract.md §2.3). Every param is optional:
    None means the description does not talk about it, so the preset keeps its value. The
    names are plain strings here; code checks them with the rule of PersonaText (§2.4 item 3),
    so an odd name does not fail the whole call. No voice_id: it comes from the preset.
    Keys the schema does not have (voice_id, gender, notes) are dropped, not an error, so one
    extra key does not turn into a schema retry and a 503 (self-review #178)."""

    model_config = ConfigDict(extra="ignore")

    name: str | None = None
    self_pronoun: str | None = None
    call_user: str | None = None
    formality: OneToThree | None = None
    energy: OneToThree | None = None
    strictness: OneToThree | None = None
    humor: StrictInt | None = Field(default=None, ge=0, le=2)
    emoji: StrictBool | None = None
    explain_style: Literal["step_by_step", "example_first", "concise"] | None = None
    frequency: Literal["low", "med", "high"] | None = None
    personality: Literal["curious", "playful", "diligent"] | None = None
    refused: list[str] = Field(default_factory=list)


class PersonaPreviewResult(ApiModel):
    """Structured output of persona_preview (§2.5): one sentence in this voice."""

    model_config = ConfigDict(extra="ignore")

    sample: NonBlank


class PersonaDraft(ApiModel):
    """Response of POST /personas/extract. Nothing is saved until PUT."""

    params: TutorParams | BuddyParams  # by the `kind` of the request
    refused: list[str]  # the parts it cannot do, for the box "ทำให้ไม่ได้: …" (UC-01 E4)
    sample: str  # persona_preview (UM-07)


# --- persona profiles ---------------------------------------------------------------


def _no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("description may hold no NUL character")
    return value


# Kept as sent, but a Postgres text column cannot hold U+0000: the user's error, not a 503
# (persona-profile-db.md §2.3 item 4).
Description = Annotated[str, AfterValidator(_no_nul)]


class TutorProfileRequest(ApiModel):
    """Body of PUT /me/tutor-profile. `description` is null for a preset."""

    params: TutorParams
    description: Description | None


class TutorProfile(TutorProfileRequest):
    """Response of GET and PUT /me/tutor-profile."""

    version: int = Field(ge=1)


class BuddyProfileRequest(ApiModel):
    """Body of PUT /me/buddy-profile. No buddy (UC-01 A2) is `enabled: false`; params may stay,
    so turning the buddy back on does not lose them."""

    enabled: StrictBool
    params: BuddyParams | None
    description: Description | None

    @model_validator(mode="after")
    def _on_needs_params(self) -> Self:
        if self.enabled and self.params is None:
            raise ValueError("enabled needs params")
        return self


class BuddyProfile(BuddyProfileRequest):
    """Response of GET and PUT /me/buddy-profile."""

    version: int = Field(ge=1)


# --- profile -----------------------------------------------------------------------

EducationLevel = Literal["lower_secondary", "upper_secondary", "university", "other"]
ExplainLanguage = Literal["th_en", "th", "en"]  # ไทย + ศัพท์อังกฤษ / ไทยล้วน / English

# display-name.md §2.3 item 1b: the web does not check the name itself and shows this as it is.
NICKNAME_RULES = "ชื่อใช้ได้แค่ตัวอักษรไทย อังกฤษ ตัวเลข และช่องว่าง ยาวไม่เกิน {max} ตัว (นับสระและวรรณยุกต์ด้วย)"


def _nickname_error() -> PydanticCustomError:
    cap = get_settings().ai.guards.max_persona_text_chars
    return PydanticCustomError(USER_MESSAGE, NICKNAME_RULES.format(max=cap))


class ProfileRequest(ApiModel):
    """Body of PUT /me/profile."""

    nickname: PersonaText  # reaches the prompt like the persona params
    education_level: EducationLevel
    explain_language: ExplainLanguage
    # TM-09; has no column yet (api.md รอตัดสิน v1.12 ข้อ 1): accepted, not saved
    # (persona-profile-db.md §2.5 item 2).
    auto_read: StrictBool

    @field_validator("nickname", mode="wrap")
    @classmethod
    def _nickname_message(cls, value: Any, handler: ValidatorFunctionWrapHandler) -> str:
        """The Thai message of PATCH for a name that breaks the rules (§2.5 item 4). A blank
        name or another type keeps the plain error: PUT needs a name."""
        try:
            return handler(value)
        except ValidationError:
            if isinstance(value, str) and value.strip():
                raise _nickname_error() from None
            raise


_PERSONA_TEXT_ADAPTER = TypeAdapter(PersonaText)


class ProfilePatch(ApiModel):
    """Body of PATCH /me/profile: only the fields to change (display-name.md §2.3). Blank or
    null nickname = clear it, so the room calls the user "คุณ" again."""

    nickname: StrictStr | None = None

    @field_validator("nickname")
    @classmethod
    def _nickname_rules(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return _PERSONA_TEXT_ADAPTER.validate_python(value)
        except ValidationError:
            raise _nickname_error() from None

    @model_validator(mode="after")
    def _not_empty(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("send at least one field")
        return self

    def changes(self) -> dict[str, Any]:
        """The sent fields after the rules, for the update."""
        return self.model_dump(include=self.model_fields_set)


class Profile(ApiModel):
    """Response of GET, PUT and PATCH /me/profile."""

    nickname: str | None  # the signup trigger copies it from the Google name
    education_level: EducationLevel | None  # null until S06
    explain_language: ExplainLanguage
    auto_read: bool
    # Computed: crew without a tutor or buddy profile, then profile while education_level is
    # null, else done. The web returns to the page left unfinished (UC-01 E6).
    setup_step: Literal["crew", "profile", "done"]
