"""The medium gaps of the Step 10 security review."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.main import create_app
from app.models.email import OutboundEmail
from app.models.enums import EmailStatus, InboundStatus
from app.services import email_in, email_out
from app.services.storage import MemoryStorage
from tests.auth_helpers import SentEmail, World, csrf, login
from tests.email_helpers import raw_email

PRODUCTION: dict[str, object] = {
    "environment": "production",
    "database_url": "postgresql+psycopg://u:real@localhost/x",
    "jwt_secret": "s" * 40,
    "cookie_secure": True,
    "cookie_samesite": "lax",
    "imap_host": None,
    "imap_password": None,
    "s3_access_key": None,
    "s3_secret_key": None,
}


# --- Headers, docs, settings ---


def test_answers_carry_security_headers(client: TestClient) -> None:
    headers = client.get("/api/health").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert "strict-transport-security" not in headers


def test_production_hides_the_docs_and_requires_https() -> None:
    api = create_app(Settings.model_validate(PRODUCTION))
    with TestClient(api) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            response = client.get(path)
            assert response.status_code == 404, path
            assert "strict-transport-security" in response.headers
    assert api.openapi()["paths"]  # the web client can still be generated


@pytest.mark.parametrize(
    "example",
    [
        {"jwt_secret": "change-me-to-a-long-random-string-of-at-least-32-chars"},
        {"database_url": "postgresql+psycopg://u:change-me-local-only@db/x"},
        {"s3_secret_key": "local-dev-secret"},
        {"imap_password": "local-dev"},
    ],
)
def test_production_refuses_example_secrets(example: dict[str, str]) -> None:
    with pytest.raises(ValidationError, match="example password or secret"):
        Settings.model_validate({**PRODUCTION, **example})


def test_an_unset_environment_means_production() -> None:
    assert Settings.model_fields["environment"].default == "production"


# --- Rate limits ---


def _raise_ticket(client: TestClient, world: World, title: str = "Broken"):
    return client.post(
        "/api/tickets",
        json={
            "project_id": str(world.ticket_a.project_id),
            "title": title,
            "description": "d",
            "type": "BUG",
        },
        headers=csrf(client),
    )


def test_tickets_are_limited_per_person(
    client: TestClient, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "tickets_per_hour", 2)
    login(client, world.customer_a.email)
    assert [_raise_ticket(client, world).status_code for _ in range(2)] == [201, 201]
    blocked = _raise_ticket(client, world)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0

    login(client, world.admin.email)  # someone else is not affected
    assert _raise_ticket(client, world).status_code == 201


def test_replies_are_limited(
    client: TestClient, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "replies_per_10_minutes", 1)
    login(client, world.customer_a.email)
    url = f"/api/tickets/{world.ticket_a.id}/messages"
    first = client.post(url, data={"body": "one"}, headers=csrf(client))
    second = client.post(url, data={"body": "two"}, headers=csrf(client))
    assert (first.status_code, second.status_code) == (201, 429)


def test_both_ways_of_inviting_share_one_limit(
    client: TestClient,
    world: World,
    outbox: list[SentEmail],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "invites_per_hour", 1)
    login(client, world.admin.email)
    first = client.post(
        "/api/users/invite",
        json={"email": "n@t.example", "full_name": "N", "role": "AGENT"},
        headers=csrf(client),
    )
    second = client.post(
        f"/api/customers/{world.customer_a_company.id}/contacts",
        json={"email": "m@company-a.example", "full_name": "M"},
        headers=csrf(client),
    )
    assert (first.status_code, second.status_code) == (201, 429)
    assert len(outbox) == 1


def test_password_resets_are_limited_per_computer(
    client: TestClient,
    world: World,
    outbox: list[SentEmail],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "resets_per_ip_per_hour", 1)
    url = "/api/auth/password-reset/request"
    client.post(url, json={"email": world.admin.email})
    response = client.post(url, json={"email": world.agent_a.email})
    assert response.status_code == 202  # same answer, but nothing is sent
    assert len(outbox) == 1


# --- Sizes ---


def test_a_very_large_request_is_refused() -> None:
    small = get_settings().model_copy(update={"request_max_bytes": 1000})
    with TestClient(create_app(small)) as client:
        response = client.post(
            "/api/auth/login",
            content=b"x" * 2000,
            headers={"Content-Type": "application/json"},
        )
    assert response.status_code == 413


def test_a_too_large_email_is_recorded_and_skipped(db: Session, world: World) -> None:
    raw = raw_email(sender=world.customer_a.email)
    row = email_in.process(db, MemoryStorage(), raw, too_large=True)
    assert row is not None
    assert row.status == InboundStatus.IGNORED
    assert row.reason == "The email is too large."
    assert row.ticket_id is None


# --- Line breaks ---


@pytest.mark.parametrize("title", ["one\ntwo", "one\r\ntwo", "one\u2028two"])
def test_a_title_is_one_line(client: TestClient, world: World, title: str) -> None:
    login(client, world.customer_a.email)
    response = _raise_ticket(client, world, title)
    assert response.status_code == 422
    assert "one line" in response.json()["detail"][0]["msg"]


def test_a_name_is_one_line(client: TestClient, world: World) -> None:
    login(client, world.admin.email)
    response = client.patch(
        f"/api/users/{world.customer_a.id}",
        json={"full_name": "A\nB"},
        headers=csrf(client),
    )
    assert response.status_code == 422


def test_an_email_subject_with_a_line_break_becomes_one_line() -> None:
    assert email_in.ticket_title("Re: one\r\n two") == "one two"


def _queued(client: TestClient, db: Session, world: World) -> OutboundEmail:
    login(client, world.customer_a.email)
    assert _raise_ticket(client, world).status_code == 201
    row = db.scalars(select(OutboundEmail)).first()
    assert row is not None
    return row


def test_old_data_with_line_breaks_still_sends(
    client: TestClient, db: Session, world: World
) -> None:
    row = _queued(client, db, world)
    row.subject = "one\ntwo"
    row.user.full_name = "A\nB"
    message = email_out.build_message(row)
    assert message["Subject"] == "one two"


def test_an_email_that_cannot_be_built_is_not_retried(
    client: TestClient,
    db: Session,
    world: World,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    row = _queued(client, db, world)

    def broken(email: OutboundEmail) -> None:
        raise ValueError("bad header")

    monkeypatch.setattr(email_out, "build_message", broken)
    sent: list[object] = []
    assert email_out.deliver(db, row.id, sent.append) is False
    assert row.status == EmailStatus.FAILED and sent == []


# --- Staff tags ---


def test_customers_do_not_see_or_search_tags(client: TestClient, world: World) -> None:
    login(client, world.admin.email)
    url = f"/api/tickets/{world.ticket_a.id}"
    client.patch(url, json={"tags": ["staff-label"]}, headers=csrf(client))
    assert client.get(url).json()["tags"] == ["staff-label"]
    assert client.get("/api/tickets?tag=nothing").json()["total"] == 0

    login(client, world.customer_a.email)
    assert client.get(url).json()["tags"] == []
    # The filter is ignored, so it cannot be used to guess tags.
    assert client.get("/api/tickets?tag=nothing").json()["total"] == 1
