"""Clear 422 messages.

FastAPI's default answer for bad input is correct but hard to read
("String should have at least 1 character") and it echoes the input back,
which could include a password. This handler keeps the same shape
({"detail": [{"loc", "msg", "type"}]}) so clients do not change, but writes
the message for people and never returns the input.
"""

import logging
from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app.services.errors import (
    ConflictError,
    NotFoundError,
    ServiceError,
    TooLargeError,
)

logger = logging.getLogger(__name__)

# Where FastAPI found the value. Not part of the field name.
_SOURCES = {"body", "query", "path", "header", "cookie"}


def _label(loc: tuple[Any, ...]) -> str:
    parts = [str(p) for p in loc if p not in _SOURCES and not isinstance(p, int)]
    if not parts:
        return ""
    return parts[-1].replace("_", " ").capitalize()


def friendly_message(error: dict[str, Any]) -> str:
    label = _label(tuple(error.get("loc", ())))
    kind: str = error.get("type", "")
    ctx: dict[str, Any] = error.get("ctx") or {}
    raw = str(error.get("msg", "Invalid value."))
    if not label:
        # A rule about the whole form (a model validator): already a sentence.
        return raw.removeprefix("Value error, ")
    if kind == "missing":
        return f"{label} is required."
    if kind == "string_too_short":
        if ctx.get("min_length") == 1:
            return f"{label} cannot be empty."
        return f"{label} must be at least {ctx.get('min_length')} characters."
    if kind == "string_too_long":
        return f"{label} must be at most {ctx.get('max_length')} characters."
    if kind == "value_error" and "valid email" in raw:
        return f"{label} is not a valid email address."
    if kind == "uuid_parsing":
        return f"{label} is not a valid id."
    if kind == "enum" or kind == "literal_error":
        return f"{label} must be one of: {ctx.get('expected', '')}."
    return f"{label}: {raw.removeprefix('Value error, ')}"


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    detail = [
        {"loc": list(e.get("loc", ())), "msg": friendly_message(e), "type": e["type"]}
        for e in exc.errors()
    ]
    return JSONResponse({"detail": detail}, status.HTTP_422_UNPROCESSABLE_CONTENT)


def _service_status(exc: ServiceError) -> int:
    if isinstance(exc, NotFoundError):
        return status.HTTP_404_NOT_FOUND
    if isinstance(exc, ConflictError):
        return status.HTTP_409_CONFLICT
    if isinstance(exc, TooLargeError):
        return status.HTTP_413_CONTENT_TOO_LARGE
    return status.HTTP_400_BAD_REQUEST  # RuleError and anything else


async def service_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """A rule broken in a service becomes 400, 404 or 409 with its message."""
    assert isinstance(exc, ServiceError)
    return JSONResponse({"detail": str(exc)}, _service_status(exc))


async def data_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """A value the database cannot store, such as a NUL character in text or a
    number too large: the caller's mistake (400), not a server error."""
    assert isinstance(exc, DataError)
    # The driver's message only. The full error would put user input in the log.
    logger.warning("Rejected a value the database cannot store: %s", exc.orig)
    return JSONResponse(
        {"detail": "Some of the text or numbers sent are not valid."},
        status.HTTP_400_BAD_REQUEST,
    )
