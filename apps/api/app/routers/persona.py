"""Persona, profile and account endpoints (specs/system/api.md v1.12 "Persona และโปรไฟล์",
"บัญชี").

POST /personas/extract with a token calls persona_extract and persona_preview
(specs/features/ai/persona-extract.md); without one it keeps the stub. GET and PATCH /me/profile
with a token read and write the `profiles` row (specs/features/platform/display-name.md); without
one they keep the stub. The rest are stubs until
the profile tables are wired: they serve fixture data from app/stubs/ and send `X-Stub: true`,
so May can wire S04-S06. Nothing is saved or deleted. Shapes and request rules are checked by
tests/unit/test_persona_api_contract.py, which the real endpoints must also pass.
"""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from pydantic import ValidationError

from app import stubs
from app.ai.call_context import ai_call_context
from app.ai.gateway import AIProviderError, AISchemaError, Gateway, get_gateway
from app.auth import AuthContext, get_auth
from app.db.errors import DB_DOWN_MESSAGE, DbUnavailableError, unavailable
from app.db.profile import ProfileRecord, ProfileRepository, get_profile_repository
from app.domain.profile import setup_step
from app.models.error import (
    ErrorResponse,
    error_response,
    too_long_message,
    unavailable_docs,
)
from app.models.persona import (
    BuddyProfile,
    BuddyProfileRequest,
    ExtractPersonaRequest,
    PersonaDraft,
    PersonaPresets,
    Profile,
    ProfilePatch,
    ProfileRequest,
    TutorProfile,
    TutorProfileRequest,
)
from app.rate_limit import RATE_LIMITED_DOCS, chat_rate_limit
from app.services.persona import UnknownPresetError, base_params, draft_persona

log = logging.getLogger(__name__)
router = APIRouter(tags=["persona"])

# persona-extract.md §2.6 (UC-01 E5): the web offers "ลองใหม่" and "ใช้แบบสำเร็จรูป".
PERSONA_UNAVAILABLE = "ตอนนี้แปลงคำบรรยายไม่ได้ ลองใหม่ หรือใช้แบบสำเร็จรูปที่เลือกไว้"

_NOT_SET: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "not_found: not set yet"},
}
_INVALID: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "Invalid body"},
}
_INVALID_OR_TOO_LONG: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "Invalid body or message_too_long"},
}

_STUB_VERSION = 2  # one edit after the first save; the fixture's version is never counted up


@router.get("/personas/presets")
async def get_presets(response: Response) -> PersonaPresets:
    """Tutors and buddies to choose from, each with a sample sentence (UM-03, UM-04).

    stub — the people of wireframe S04; their params are the stub's own
    """
    response.headers.update(stubs.HEADERS)
    return PersonaPresets.model_validate(stubs.personas()["presets"])


@router.post(
    "/personas/extract",
    response_model=PersonaDraft,  # errors return a JSONResponse, so the return type is Any
    responses={
        **_INVALID_OR_TOO_LONG,
        **RATE_LIMITED_DOCS,
        **unavailable_docs("persona_unavailable"),
    },
    dependencies=[Depends(chat_rate_limit)],
)
async def extract_persona(
    body: ExtractPersonaRequest,
    response: Response,
    auth: Annotated[AuthContext | None, Depends(get_auth)],
    gateway: Annotated[Gateway, Depends(get_gateway)],
) -> Any:
    """Free text → params, the parts it cannot do, and a sample sentence (UM-05, UM-07).
    What the description does not talk about comes from `base_preset_id`, or the first preset
    of the kind. Nothing is saved.

    without a token: stub — the same draft of that kind, whatever was described; no AI call
    """
    error = stubs.error if auth is None else error_response
    if too_long := too_long_message(body.description):
        return error(422, "message_too_long", too_long)
    try:
        base = base_params(body.kind, body.base_preset_id)
    except UnknownPresetError:
        return error(422, "validation_error", f"base_preset_id is not a {body.kind} preset")
    if auth is None:
        response.headers.update(stubs.HEADERS)
        return PersonaDraft.model_validate(stubs.personas()["drafts"][body.kind])
    try:
        with ai_call_context(tenant_id=auth.tenant_id, user_id=auth.user_id):
            return await draft_persona(gateway, body.kind, body.description, base)
    except (AIProviderError, AISchemaError) as failure:
        log.warning("persona extract failed: %s", type(failure).__name__)
        return error_response(503, "persona_unavailable", PERSONA_UNAVAILABLE)


@router.get("/me/tutor-profile", responses=_NOT_SET)
async def get_tutor_profile(response: Response) -> TutorProfile:
    """The user's tutor persona (UM-09); 404 before S04.

    stub — always พี่ตาล, the tutor of the room fixture
    """
    response.headers.update(stubs.HEADERS)
    return TutorProfile.model_validate(stubs.personas()["tutor_profile"])


@router.put(
    "/me/tutor-profile",
    response_model=TutorProfile,  # errors return a JSONResponse, so the return type is Any
    responses=_INVALID_OR_TOO_LONG,
)
async def put_tutor_profile(body: TutorProfileRequest, response: Response) -> Any:
    """Save the tutor persona; it applies from the next turn (UM-03, UM-05, UM-09).

    stub — answers with what was sent; nothing is saved
    """
    if too_long := too_long_message(body.description):
        return stubs.error(422, "message_too_long", too_long)
    response.headers.update(stubs.HEADERS)
    return TutorProfile(params=body.params, description=body.description, version=_STUB_VERSION)


@router.get("/me/buddy-profile", responses=_NOT_SET)
async def get_buddy_profile(response: Response) -> BuddyProfile:
    """The user's buddy persona, or that there is no buddy (UM-09); 404 before S04.

    stub — always มีน, the buddy of the room fixture
    """
    response.headers.update(stubs.HEADERS)
    return BuddyProfile.model_validate(stubs.personas()["buddy_profile"])


@router.put(
    "/me/buddy-profile",
    response_model=BuddyProfile,  # errors return a JSONResponse, so the return type is Any
    responses=_INVALID_OR_TOO_LONG,
)
async def put_buddy_profile(body: BuddyProfileRequest, response: Response) -> Any:
    """Save the buddy persona, or no buddy with enabled false (UM-04, UM-05, UM-09).

    stub — answers with what was sent; nothing is saved
    """
    if too_long := too_long_message(body.description):
        return stubs.error(422, "message_too_long", too_long)
    response.headers.update(stubs.HEADERS)
    return BuddyProfile(
        enabled=body.enabled,
        params=body.params,
        description=body.description,
        version=_STUB_VERSION,
    )


# display-name.md §2.2 item 1: the row comes from the signup trigger and is never created here.
NO_PROFILE = "ไม่พบโปรไฟล์ของบัญชีนี้"

_PROFILE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "not_found: the user has no profiles row"},
    **unavailable_docs("db_unavailable"),
}


def _profile_of(record: ProfileRecord) -> Profile:
    return Profile.model_validate(
        {
            "nickname": record.nickname,
            "education_level": record.education_level,
            "explain_language": record.explain_language,
            "auto_read": False,  # no column yet (api.md รอตัดสิน v1.12 ข้อ 1)
            "setup_step": setup_step(
                has_tutor_profile=record.has_tutor_profile,
                has_buddy_profile=record.has_buddy_profile,
                education_level=record.education_level,
            ),
        }
    )


def _answer(read: Any) -> Any:
    """The profile, 404 without a row, or 503 when the database fails (display-name.md §2.6)."""
    try:
        record = read()
    except DbUnavailableError:
        return error_response(503, "db_unavailable", DB_DOWN_MESSAGE)
    if record is None:
        return error_response(404, "not_found", NO_PROFILE)
    try:
        return _profile_of(record)
    except ValidationError as error:
        # free text columns with no CHECK (0001_init.sql): a value outside the API enums is an
        # unexpected row shape, a 503 like any other database failure, never a bare 500
        unavailable("profiles row shape", error)
        return error_response(503, "db_unavailable", DB_DOWN_MESSAGE)


# GET leaves 404 out of its OpenAPI docs: test_persona_api_contract.py (reviewed) fixes its
# documented errors at 401 and 503. It still answers 404 without a row (display-name.md AC-no-row).
@router.get("/me/profile", response_model=Profile, responses=unavailable_docs("db_unavailable"))
def get_profile(
    response: Response,
    repo: Annotated[ProfileRepository | None, Depends(get_profile_repository)],
) -> Any:
    """Nickname, education level, language, auto read and how far setup got (UM-08, UC-01 E6).
    The nickname comes back as stored (a Google name is not filtered), so the user can fix it.

    without a token: stub — ปาล of the room fixture, setup finished
    """
    if repo is None:
        response.headers.update(stubs.HEADERS)
        return Profile.model_validate(stubs.personas()["profile"])
    return _answer(repo.get)


@router.patch("/me/profile", response_model=Profile, responses={**_INVALID, **_PROFILE_ERRORS})
def patch_profile(
    body: ProfilePatch,
    response: Response,
    repo: Annotated[ProfileRepository | None, Depends(get_profile_repository)],
) -> Any:
    """Change only the sent fields of the profile; for now only `nickname` (UM-08, UM-09).
    Blank or null clears it. A refused nickname is 422 with a Thai message the web shows as
    it is. The next session uses the new name.

    without a token: stub — the fixture with the sent fields; nothing is saved
    """
    if repo is None:
        response.headers.update(stubs.HEADERS)
        return Profile.model_validate({**stubs.personas()["profile"], **body.changes()})
    return _answer(lambda: repo.update(body.changes()))


@router.put("/me/profile", responses=_INVALID)
async def put_profile(body: ProfileRequest, response: Response) -> Profile:
    """Save the profile of S06 or the settings page (UM-08, UM-09).

    stub — answers with what was sent; nothing is saved
    """
    response.headers.update(stubs.HEADERS)
    return Profile(**body.model_dump(), setup_step="done")


@router.delete("/me", status_code=204)
async def delete_me(response: Response) -> None:
    """Delete the account and all its data (UM-10).

    stub — NOTHING is deleted
    """
    response.headers.update(stubs.HEADERS)
