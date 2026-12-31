"""Structured logs: one line per event, as JSON in production.

Every request gets an id. It is added to every line written while handling
that request and returned in the X-Request-ID header, so one user's problem
can be found in the logs. Never log bodies, query strings or email addresses.
"""

import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from datetime import UTC, datetime

from fastapi import Request, Response

from app.core.config import Settings

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
requests_log = logging.getLogger("app.requests")

# Extra fields a log call may pass: logger.info("...", extra={"status": 200}).
_FIELDS = ("method", "route", "status", "duration_ms", "user_id")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if current := request_id.get():
            line["request_id"] = current
        for name in _FIELDS:
            if name in record.__dict__:
                line[name] = record.__dict__[name]
        if record.exc_info:
            line["exception"] = self.formatException(record.exc_info)
        return json.dumps(line, default=str, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    """Easier to read while developing."""

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        fields = " ".join(
            f"{name}={record.__dict__[name]}"
            for name in _FIELDS
            if name in record.__dict__
        )
        return f"{text} {fields}" if fields else text


class _AppHandler(logging.StreamHandler):  # pyright: ignore[reportMissingTypeArgument]
    """Ours, so configure_logging can replace it without touching others."""


def configure_logging(settings: Settings) -> None:
    fmt = settings.log_format or (
        "json" if settings.environment == "production" else "text"
    )
    handler = _AppHandler()
    handler.setFormatter(
        JsonFormatter()
        if fmt == "json"
        else TextFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    for old in [h for h in root.handlers if isinstance(h, _AppHandler)]:
        root.removeHandler(old)
    root.addHandler(handler)
    root.setLevel(settings.log_level)
    # Uvicorn's lines go through ours. Its access log is replaced by
    # log_requests: it would include query strings, such as search words.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        other = logging.getLogger(name)
        other.handlers.clear()
        other.propagate = name != "uvicorn.access"


async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    current = uuid.uuid4().hex
    token = request_id.set(current)
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = current
        return response
    finally:
        # The route pattern ("/api/tickets/{ticket_id}"), not the real address.
        route = request.scope.get("route")
        requests_log.log(
            logging.ERROR if status >= 500 else logging.INFO,
            "request",
            extra={
                "method": request.method,
                "route": getattr(route, "path", "unmatched"),
                "status": status,
                "duration_ms": round((time.perf_counter() - started) * 1000),
                "user_id": getattr(request.state, "user_id", None),
            },
        )
        request_id.reset(token)
