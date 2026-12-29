"""In-app notifications and the ticket emails each event writes."""

import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models.conversation import Notification
from app.models.enums import EmailStatus, MessageVisibility, TicketStatus
from app.models.ticket import Ticket
from app.models.user import User
from app.services import email_out
from app.services.storage import MemoryStorage, get_storage
from tests.auth_helpers import World, csrf, login
from tests.email_helpers import emails_to
from tests.ticket_helpers import make_ticket


@pytest.fixture(autouse=True)
def storage() -> Iterator[MemoryStorage]:
    memory = MemoryStorage()
    app.dependency_overrides[get_storage] = lambda: memory
    yield memory
    app.dependency_overrides.pop(get_storage, None)


def notes_of(db: Session, user: User) -> list[Notification]:
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at, Notification.id)
        )
    )


def post(client: TestClient, ticket_id: object, body: str, **form: object):
    return client.post(
        f"/api/tickets/{ticket_id}/messages",
        headers=csrf(client),
        data={"body": body, **form},
    )


def test_new_ticket_tells_the_team_and_sends_a_receipt(
    client: TestClient, db: Session, world: World, queued_emails: list[uuid.UUID]
) -> None:
    login(client, "a@company-a.example")
    response = client.post(
        "/api/tickets",
        headers=csrf(client),
        json={
            "project_id": str(world.ticket_a.project_id),
            "title": "Export is empty",
            "description": "The CSV has no rows.",
            "type": "BUG",
        },
    )
    assert response.status_code == 201
    ticket_id = uuid.UUID(response.json()["id"])
    created = db.get(Ticket, ticket_id)
    assert created is not None
    [note] = notes_of(db, world.agent_a)
    assert note.kind == "ticket.created"
    assert note.title == f"{created.display_number}: new ticket"
    [to_agent] = emails_to(db, world.agent_a, created)
    [receipt] = emails_to(db, world.customer_a, created)
    assert to_agent.subject == f"[{created.display_number}] New ticket: Export is empty"
    assert "We received your ticket" in receipt.subject
    assert notes_of(db, world.customer_a) == []  # they did it themselves
    # Handed to the worker only after the commit, once each.
    assert sorted(queued_emails) == sorted([to_agent.id, receipt.id])


def test_emails_wait_for_the_commit_and_a_rollback_drops_them(
    db: Session, world: World, queued_emails: list[uuid.UUID]
) -> None:
    def queue_one() -> None:
        email_out.queue(
            db, to=world.customer_a, ticket=world.ticket_a, subject="Hi", body="Text"
        )

    queue_one()
    assert queued_emails == []  # not before the commit
    db.commit()
    assert len(queued_emails) == 1
    queue_one()
    db.rollback()
    db.commit()
    assert len(queued_emails) == 1  # the rolled-back one is never sent


def test_staff_reply_tells_the_customer(
    client: TestClient, db: Session, world: World
) -> None:
    login(client, "agent@t.example")
    assert post(client, world.ticket_a.id, "Please try again now.").status_code == 201
    [note] = notes_of(db, world.customer_a)
    assert note.kind == "message.reply"
    assert note.body == "Please try again now."
    [email] = emails_to(db, world.customer_a, world.ticket_a)
    assert "Please try again now." in email.body
    assert email.visibility == MessageVisibility.PUBLIC


def test_internal_note_never_reaches_the_customer(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, owner=world.agent_a)
    login(client, "admin@t.example")
    response = post(
        client,
        ticket.id,
        "Customer is on the old plan.",
        visibility="INTERNAL",
        mention_ids=str(world.agent_a.id),
    )
    assert response.status_code == 201
    assert notes_of(db, world.customer_a) == []
    assert emails_to(db, world.customer_a, ticket) == []
    [mention] = emails_to(db, world.agent_a, ticket)
    assert mention.visibility == MessageVisibility.INTERNAL
    assert "internal note (staff only)" in mention.body
    [note] = notes_of(db, world.agent_a)
    assert note.kind == "message.mention"  # told once, not twice as owner


def test_internal_email_to_a_customer_is_refused_twice(
    db: Session, world: World
) -> None:
    refused = email_out.queue(
        db,
        to=world.customer_a,
        ticket=world.ticket_a,
        subject="Note",
        body="secret",
        visibility=MessageVisibility.INTERNAL,
    )
    assert refused is None
    # Even a row written by mistake is never sent.
    row = email_out.queue(
        db, to=world.agent_a, ticket=world.ticket_a, subject="Note", body="secret"
    )
    assert row is not None
    row.user = world.customer_a
    row.visibility = MessageVisibility.INTERNAL
    db.commit()
    sent: list[object] = []
    assert email_out.deliver(db, row.id, sent.append) is False
    assert sent == []
    assert row.status == EmailStatus.FAILED


def test_customer_reply_tells_the_owner(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(
        db, world, status=TicketStatus.IN_PROGRESS, owner=world.agent_a
    )
    login(client, "a@company-a.example")
    assert post(client, ticket.id, "Still broken on my side.").status_code == 201
    [email] = emails_to(db, world.agent_a, ticket)
    assert "Still broken on my side." in email.body
    assert notes_of(db, world.agent_a)[0].kind == "message.reply"


def test_assignment_tells_the_new_owner_but_not_yourself(
    client: TestClient, db: Session, world: World
) -> None:
    login(client, "admin@t.example")
    url = f"/api/tickets/{world.ticket_a.id}/assign"
    body: dict[str, object] = {"owner_id": str(world.agent_a.id), "helper_ids": []}
    assert client.post(url, headers=csrf(client), json=body).status_code == 200
    [email] = emails_to(db, world.agent_a, world.ticket_a)
    assert "Assigned to you" in email.subject
    login(client, "agent@t.example")
    ticket = make_ticket(db, world)
    url = f"/api/tickets/{ticket.id}/assign"
    assert client.post(url, headers=csrf(client), json=body).status_code == 200
    assert emails_to(db, world.agent_a, ticket) == []  # took it themselves


def test_resolving_asks_the_customer_to_confirm(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(
        db, world, status=TicketStatus.IN_PROGRESS, owner=world.agent_a
    )
    login(client, "agent@t.example")
    response = client.post(
        f"/api/tickets/{ticket.id}/status",
        headers=csrf(client),
        json={"status": "RESOLVED"},
    )
    assert response.status_code == 200
    [email] = emails_to(db, world.customer_a, ticket)
    assert email.subject.startswith(f"[{ticket.display_number}] Fixed:")
    assert notes_of(db, world.customer_a)[0].kind == "ticket.resolved"


def test_notification_list_read_and_read_all(
    client: TestClient, db: Session, world: World
) -> None:
    login(client, "agent@t.example")
    post(client, world.ticket_a.id, "First answer.")
    post(client, world.ticket_a.id, "Second answer.")
    login(client, "a@company-a.example")
    listed = client.get("/api/notifications").json()
    assert listed["unread"] == 2
    assert [n["body"] for n in listed["items"]] == ["Second answer.", "First answer."]
    first = listed["items"][1]["id"]
    url = f"/api/notifications/{first}/read"
    assert client.post(url, headers=csrf(client)).status_code == 204
    assert client.get("/api/notifications").json()["unread"] == 1
    read_all = client.post("/api/notifications/read-all", headers=csrf(client))
    assert read_all.status_code == 204
    assert client.get("/api/notifications").json()["unread"] == 0
    # Someone else's notification does not exist for you.
    login(client, "b@company-b.example")
    assert client.get("/api/notifications").json()["items"] == []
    assert client.post(url, headers=csrf(client)).status_code == 404
