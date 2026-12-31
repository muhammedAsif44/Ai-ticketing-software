"""Sentry error alerts. Off unless SENTRY_DSN is set.

Ticket text, passwords, cookies and email addresses must not leave the
server, so everything Sentry would collect automatically is switched off.
An alert carries the error, where it happened and the route.
"""

from typing import Any

import sentry_sdk

from app.core.config import Settings

_OFF: Any = {"mode": "off"}


def init_sentry(settings: Settings, **options: Any) -> bool:
    """Start Sentry. options: extra settings, used by tests."""
    if not settings.sentry_dsn:
        return False
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        release=settings.release,
        data_collection={
            "user_info": False,
            "cookies": _OFF,
            "http_headers": {"request": _OFF},
            "http_bodies": [],
            "url_query_params": _OFF,
            "database_query_data": False,
            "queues": False,  # arguments of background jobs
            "stack_frame_variables": False,  # could hold passwords
        },
        max_request_body_size="never",
        **options,
    )
    return True
