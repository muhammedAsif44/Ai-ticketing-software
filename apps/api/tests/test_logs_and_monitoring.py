"""Structured logs and Sentry: useful, and free of private data."""

import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
import sentry_sdk
from fastapi.testclient import TestClient
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from app.core.config import get_settings
from app.core.logs import JsonFormatter, configure_logging
from app.core.monitoring import init_sentry
from app.main import create_app
from tests.auth_helpers import World, login


def _requests(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "app.requests"]


def test_each_request_is_one_line_without_private_data(
    client: TestClient, world: World, caplog: pytest.LogCaptureFixture
) -> None:
    login(client, world.customer_a.email)
    caplog.clear()
    with caplog.at_level(logging.INFO, "app.requests"):
        response = client.get(f"/api/tickets/{world.ticket_a.id}?search=private-word")

    [record] = _requests(caplog)
    line = json.loads(JsonFormatter().format(record))
    assert line["method"] == "GET"
    assert line["route"] == "/api/tickets/{ticket_id}"
    assert line["status"] == 200
    assert line["user_id"] == str(world.customer_a.id)
    assert isinstance(line["duration_ms"], int)
    assert response.headers["x-request-id"]
    text = json.dumps(line)
    for secret in ("private-word", world.customer_a.email, str(world.ticket_a.id)):
        assert secret not in text


def test_lines_written_during_a_request_carry_its_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    api = create_app(get_settings())
    lines: list[dict[str, Any]] = []

    @api.get("/probe")
    def probe() -> None:
        record = logging.makeLogRecord({"name": "app.x", "msg": "inside"})
        lines.append(json.loads(JsonFormatter().format(record)))

    with TestClient(api) as client:
        response = client.get("/probe")
    assert lines[0]["request_id"] == response.headers["x-request-id"]


def test_configuring_twice_does_not_double_every_line() -> None:
    root = logging.getLogger()
    before = len(root.handlers)
    configure_logging(get_settings())
    after = len(root.handlers)
    configure_logging(get_settings())
    assert len(root.handlers) == after <= before + 1


class _Capture(Transport):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[str] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        event = envelope.get_event()
        if event is not None:
            self.events.append(json.dumps(event, default=str))


@pytest.fixture
def sentry() -> Iterator[_Capture]:
    capture = _Capture()
    settings = get_settings().model_copy(
        update={"sentry_dsn": "https://key@sentry.invalid/1"}
    )
    assert init_sentry(settings, transport=capture)
    yield capture
    sentry_sdk.init()  # off again


def test_sentry_is_off_without_a_dsn() -> None:
    assert not init_sentry(get_settings().model_copy(update={"sentry_dsn": ""}))


def test_an_alert_carries_the_error_but_nothing_private(sentry: _Capture) -> None:
    api = create_app(get_settings())
    # Joined here because Sentry sends the source lines around an error: the
    # full values must not appear in this file's own code.
    cookie, query, body, header = (
        "-".join(("SECRET", part)) for part in ("COOKIE", "QUERY", "BODY", "HEADER")
    )

    @api.post("/probe")
    def probe(body: dict[str, str]) -> None:
        password = body["password"]  # a local variable must not be sent
        raise RuntimeError(f"boom {len(password)}")

    with TestClient(api, raise_server_exceptions=False) as client:
        client.cookies.set("ticketing_access", cookie)
        client.post(
            f"/probe?token={query}",
            json={"password": body},
            headers={"X-CSRF-Token": header},
        )
    sentry_sdk.flush()

    assert sentry.events, "the error was not reported"
    everything = "".join(sentry.events)
    assert "boom" in everything
    for secret in (cookie, query, body, header):
        assert secret not in everything
