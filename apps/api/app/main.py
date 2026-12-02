import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from pydantic.json_schema import models_json_schema
from starlette.exceptions import HTTPException

from app.auth import AUTH_ERRORS, get_auth, install_auth_errors
from app.middleware import install_middleware
from app.models.error import USER_MESSAGE, error_response
from app.models.room import EVENT_MODELS
from app.routers import exam_prep, health, persona, room, scope, self_rating
from app.settings import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Load env + YAML config at boot so a bad config fails the deploy, not the first request.
    get_settings()
    yield


class _JsonLines(logging.Formatter):
    """One JSON object per line, so Cloud Logging reads ``severity`` and ``message``."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "severity": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["stack_trace"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def _configure_logging(level: str) -> None:
    """Send our ``app.*`` loggers to stderr at LOG_LEVEL. Uvicorn sets up only its own loggers,
    so without this every INFO line of the app (for example ``app.ai.calls``) is dropped."""
    logger = logging.getLogger("app")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonLines())
        logger.addHandler(handler)
    logger.setLevel(level.upper())


_configure_logging(get_settings().env.log_level)
app = FastAPI(title="anyang-api", lifespan=lifespan)
# Middleware must be added before startup, so CORS reads settings here, not in lifespan.
install_middleware(app, get_settings().env)
install_auth_errors(app)
app.include_router(health.router)  # public: app.auth.PUBLIC_PATHS
# Every other router goes in with the JWT check (api-auth.md §2.4); a test walks app.routes.
app.include_router(room.router, dependencies=[Depends(get_auth)], responses=AUTH_ERRORS)
app.include_router(scope.router, dependencies=[Depends(get_auth)], responses=AUTH_ERRORS)
app.include_router(exam_prep.router, dependencies=[Depends(get_auth)], responses=AUTH_ERRORS)
app.include_router(persona.router, dependencies=[Depends(get_auth)], responses=AUTH_ERRORS)
app.include_router(self_rating.router, dependencies=[Depends(get_auth)], responses=AUTH_ERRORS)


# --- error envelope (api.md Conventions): {"error": {"code", "message"}} ---------

_HTTP_CODES = {404: "not_found", 405: "method_not_allowed", 429: "rate_limited"}


@app.exception_handler(HTTPException)
async def _http_error(_: Request, exc: HTTPException) -> JSONResponse:
    code = _HTTP_CODES.get(exc.status_code, "http_error")
    response = error_response(exc.status_code, code, str(exc.detail))
    response.headers.update(exc.headers or {})  # e.g. Retry-After of rate_limited
    return response


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    # the Thai rule message only when it is the whole story: with any other error in the body,
    # the default message lists them all (display-name.md §2.3 item 1b)
    if errors and all(e["type"] == USER_MESSAGE for e in errors):
        return error_response(422, "validation_error", errors[0]["msg"])
    message = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in errors)
    return error_response(422, "validation_error", message)


# --- OpenAPI: SSE event payloads as components so `pnpm gen:api` types them ------


def _openapi() -> dict[str, Any]:
    if app.openapi_schema is None:
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        _, defs = models_json_schema(
            [(model, "serialization") for model in EVENT_MODELS.values()],
            ref_template="#/components/schemas/{model}",
        )
        schema.setdefault("components", {}).setdefault("schemas", {}).update(defs["$defs"])
        app.openapi_schema = schema
    return app.openapi_schema


app.openapi = _openapi  # type: ignore[method-assign]
