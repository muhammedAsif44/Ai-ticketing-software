"""Cookie settings: SameSite=None for embedded browsers in local development."""

import pytest
from fastapi import Response
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.routers.deps import clear_session_cookies, set_session_cookies
from app.services.auth import SessionTokens

SECRET = "x" * 40


def _settings(**values: object) -> Settings:
    return Settings(database_url="postgresql://x", jwt_secret=SECRET, **values)  # pyright: ignore[reportArgumentType]


def test_samesite_none_needs_secure() -> None:
    with pytest.raises(
        ValidationError, match="COOKIE_SAMESITE=none needs COOKIE_SECURE=true"
    ):
        _settings(cookie_samesite="none", cookie_secure=False)


def test_samesite_defaults_to_lax(monkeypatch: pytest.MonkeyPatch) -> None:
    # Ignore the environment and apps/api/.env, to see the value in the code.
    monkeypatch.delenv("COOKIE_SAMESITE", raising=False)
    assert _settings(_env_file=None).cookie_samesite == "lax"


def test_cookies_use_the_samesite_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = _settings(cookie_samesite="none", cookie_secure=True)
    monkeypatch.setattr("app.routers.deps.get_settings", lambda: settings)
    from datetime import UTC, datetime, timedelta

    later = datetime.now(UTC) + timedelta(minutes=5)
    tokens = SessionTokens("a", "r", "c", later, later)
    response = Response()
    set_session_cookies(response, tokens)
    cleared = Response()
    clear_session_cookies(cleared)

    for headers in (response.headers, cleared.headers):
        cookies = headers.getlist("set-cookie")
        assert len(cookies) == 3
        assert all(
            "samesite=none" in c.lower() and "secure" in c.lower() for c in cookies
        )


def test_app_settings_still_lax_in_tests() -> None:
    assert get_settings().cookie_samesite == "lax"
