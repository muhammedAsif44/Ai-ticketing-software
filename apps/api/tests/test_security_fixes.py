"""Gaps found in the Step 10 security review (docs/step-10-security-review.md)."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import StaffRole, User
from app.models.email import OutboundEmail
from app.models.enums import InboundStatus, TicketScope
from app.services import email_in
from app.services.storage import MemoryStorage
from tests.auth_helpers import SentEmail, World, csrf, login
from tests.email_helpers import raw_email

SERVER = "mx.provider.example"


def _custom_role(db: Session, world: World, rights: dict[str, list[str]]) -> None:
    """Give agent A a custom role that only reaches their team's projects."""
    role = StaffRole(
        name="Limited",
        description="",
        ticket_scope=TicketScope.TEAM,
        permissions=rights,
    )
    db.add(role)
    world.agent_a.staff_role = role
    db.flush()


USER_ADMIN = {
    "tickets": ["read", "create"],
    "users": ["read", "create", "update"],
}


def _invite(client: TestClient, email: str, customer_id: object):
    return client.post(
        "/api/users/invite",
        json={
            "email": email,
            "full_name": "New Person",
            "role": "CUSTOMER",
            "customer_id": str(customer_id),
        },
        headers=csrf(client),
    )


# --- Custom roles and other companies ---


def test_team_role_cannot_invite_into_an_unseen_company(
    client: TestClient, db: Session, world: World, outbox: list[SentEmail]
) -> None:
    _custom_role(db, world, USER_ADMIN)
    login(client, world.agent_a.email)

    other = _invite(client, "x@evil.example", world.ticket_b.project.customer_id)
    assert other.status_code == 404
    assert db.scalar(select(User).where(User.email == "x@evil.example")) is None
    assert outbox == []

    own = _invite(client, "y@company-a.example", world.customer_a_company.id)
    assert own.status_code == 201, own.text


def test_team_role_cannot_change_an_unseen_contact(
    client: TestClient, db: Session, world: World
) -> None:
    _custom_role(db, world, USER_ADMIN)
    login(client, world.agent_a.email)

    other = client.patch(
        f"/api/users/{world.customer_b.id}",
        json={"is_active": False, "full_name": "Changed"},
        headers=csrf(client),
    )
    assert other.status_code == 404
    db.refresh(world.customer_b)
    assert world.customer_b.is_active and world.customer_b.full_name != "Changed"

    own = client.patch(
        f"/api/users/{world.customer_a.id}",
        json={"full_name": "Renamed"},
        headers=csrf(client),
    )
    assert own.status_code == 200, own.text


def test_team_role_does_not_list_unseen_contacts(
    client: TestClient, db: Session, world: World
) -> None:
    _custom_role(db, world, USER_ADMIN)
    login(client, world.agent_a.email)

    body = client.get("/api/users?page_size=100").json()
    emails = {item["email"] for item in body["items"]}
    assert world.customer_a.email in emails
    assert world.admin.email in emails
    assert world.customer_b.email not in emails
    assert body["total"] == len(emails)


# --- Internal notes and staff without the right ---


NO_NOTES = {"tickets": ["read", "create", "update"]}


def _note(client: TestClient, world: World, **extra: str):
    return client.post(
        f"/api/tickets/{world.ticket_a.id}/messages",
        data={"body": "SECRET-NOTE", "visibility": "INTERNAL", **extra},
        headers=csrf(client),
    )


def test_note_is_not_notified_to_staff_without_the_right(
    client: TestClient, db: Session, world: World
) -> None:
    _custom_role(db, world, NO_NOTES)
    world.ticket_a.owner = world.agent_a
    db.flush()
    login(client, world.admin.email)
    assert _note(client, world).status_code == 201

    login(client, world.agent_a.email)
    assert "SECRET-NOTE" not in client.get("/api/notifications").text
    queued = db.scalars(select(OutboundEmail.body)).all()
    assert not any("SECRET-NOTE" in body for body in queued)


def test_cannot_mention_someone_in_a_note_they_cannot_read(
    client: TestClient, db: Session, world: World
) -> None:
    _custom_role(db, world, NO_NOTES)
    login(client, world.admin.email)

    response = _note(client, world, mention_ids=str(world.agent_a.id))
    assert response.status_code == 400
    assert "cannot see internal notes" in response.json()["detail"]
    timeline = client.get(f"/api/tickets/{world.ticket_a.id}/messages")
    assert "SECRET-NOTE" not in timeline.text


# --- Verified senders ---


@pytest.fixture
def checked_mail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "mail_auth_server", SERVER)


def _process(db: Session, world: World, results: str | None):
    headers = None if results is None else {"Authentication-Results": results}
    row = email_in.process(
        db,
        MemoryStorage(),
        raw_email(sender=world.customer_a.email, headers=headers),
    )
    assert row is not None
    return row


@pytest.mark.parametrize(
    "results",
    [
        None,
        f"{SERVER}; dmarc=none header.from=company-a.example",
        f"{SERVER}; spf=pass smtp.mailfrom=company-a.example",
        f'{SERVER}; spf=pass smtp.mailfrom="a;dmarc=pass"@evil.example',
        f"{SERVER}; spf=pass (seen;dmarc=pass)",
        "mx.evil.example; dmarc=pass",
    ],
)
def test_unverified_sender_is_refused(
    db: Session, world: World, checked_mail: None, results: str | None
) -> None:
    row = _process(db, world, results)
    assert row.status == InboundStatus.REJECTED
    assert row.ticket_id is None


def test_verified_sender_raises_a_ticket(
    db: Session, world: World, checked_mail: None
) -> None:
    row = _process(
        db,
        world,
        f"{SERVER} 1; dkim=pass header.d=company-a.example; "
        "dmarc=pass (p=REJECT) header.from=company-a.example",
    )
    assert row.status == InboundStatus.TICKET_CREATED


def test_production_reading_mail_needs_the_provider_name() -> None:
    values = {
        "environment": "production",
        "database_url": "postgresql+psycopg://u@localhost/x",
        "jwt_secret": "s" * 40,
        "cookie_secure": True,
        "cookie_samesite": "lax",
        "imap_host": "imap.example",
        # Not the local example values from apps/api/.env.
        "imap_password": None,
        "s3_access_key": None,
        "s3_secret_key": None,
    }
    with pytest.raises(ValidationError, match="MAIL_AUTH_SERVER"):
        Settings.model_validate({**values, "mail_auth_server": None})
    assert Settings.model_validate({**values, "mail_auth_server": SERVER})
