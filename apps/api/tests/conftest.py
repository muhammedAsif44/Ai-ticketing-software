"""Test setup: point the whole app at a separate test database.

This file runs before any test file is imported. It swaps DATABASE_URL for
TEST_DATABASE_URL, so development data is never touched, creates the test
database if needed, and runs every migration on it.
"""

import os
import uuid
from collections.abc import Iterator
from datetime import datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import API_ROOT, get_settings

_test_url = get_settings().test_database_url
if not _test_url:
    raise RuntimeError("Set TEST_DATABASE_URL in apps/api/.env to run tests.")
if not str(make_url(_test_url).database).endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must point at a database ending in _test.")
TEST_URL: str = _test_url

# Must happen before app.core.db is imported anywhere.
os.environ["DATABASE_URL"] = TEST_URL
os.environ["ENVIRONMENT"] = "test"
# Tests run like production: Secure cookies (the test client uses https) and
# SameSite=Lax, whatever the developer's apps/api/.env says.
os.environ["COOKIE_SECURE"] = "true"
os.environ["COOKIE_SAMESITE"] = "lax"
# Redis database 15 is only for tests; it is emptied before each auth test.
os.environ["REDIS_URL"] = "redis://127.0.0.1:6389/15"
get_settings.cache_clear()


def _create_test_database() -> None:
    url = make_url(TEST_URL)
    admin_engine = create_engine(
        url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin_engine.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": url.database},
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin_engine.dispose()


def alembic_config() -> Config:
    config = Config(
        file_=API_ROOT / "alembic.ini", toml_file=API_ROOT / "pyproject.toml"
    )
    config.attributes["database_url"] = TEST_URL
    return config


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    """Start every test run from an empty database, then migrate to head."""
    _create_test_database()
    config = alembic_config()
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.fixture
def db() -> Iterator[Session]:
    """A session whose changes are all rolled back after the test.

    Even session.commit() inside the code under test only commits a
    SAVEPOINT; the outer transaction is rolled back at the end.
    """
    engine = create_engine(TEST_URL)
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()
    engine.dispose()


# --- API fixtures shared by the route tests ---
# Imported here, after DATABASE_URL is set above, so the app uses the test DB.
from fastapi.testclient import TestClient  # noqa: E402

from app.core.db import get_db  # noqa: E402
from app.core.rate_limit import get_redis  # noqa: E402
from app.main import app  # noqa: E402
from tests.auth_helpers import SentEmail, World, build_world  # noqa: E402

# Every module that sends email. The outbox fixture replaces them all.
EMAIL_SENDERS = (
    "app.routers.auth.send_email",
    "app.routers.users.send_email",
    "app.routers.customers.send_email",
)


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    """API client on the test session. https so Secure cookies are sent."""
    # Fresh rate-limit counters (Redis database 15). redis types are incomplete.
    get_redis().flushdb()  # pyright: ignore[reportUnknownMemberType]
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def world(db: Session) -> World:
    return build_world(db)


@pytest.fixture
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> datetime:
    """The app's clock stops at FIXED_NOW (Tuesday 10:00 in Kolkata)."""
    from tests.ticket_helpers import FIXED_NOW

    monkeypatch.setattr("app.core.clock.utcnow", lambda: FIXED_NOW)
    return FIXED_NOW


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[SentEmail]:
    """Catch emails instead of sending them."""
    sent: list[SentEmail] = []

    def fake_send(to: str, subject: str, body: str) -> None:
        sent.append((to, subject, body))

    for target in EMAIL_SENDERS:
        monkeypatch.setattr(target, fake_send)
    return sent


@pytest.fixture(autouse=True)
def queued_emails(monkeypatch: pytest.MonkeyPatch) -> list[uuid.UUID]:
    """Ticket emails handed to the worker after a commit, caught instead of
    sent to Celery. Every test gets it, so no test ever fills the real queue."""
    queued: list[uuid.UUID] = []
    monkeypatch.setattr("app.services.email_out.dispatch", queued.append)
    return queued
