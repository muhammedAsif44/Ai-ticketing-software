"""Merging duplicate tickets: only tickets of one requester, keeps every message."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Message, StaffRole, Ticket
from app.models.enums import MessageVisibility, TicketStatus
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import history, make_ticket


def _merge(client: TestClient, source: Ticket, target: Ticket):
    return client.post(
        f"/api/tickets/{source.id}/merge",
        headers=csrf(client),
        json={"target_id": str(target.id)},
    )


def _count(db: Session, ticket: Ticket) -> int:
    query = (
        select(func.count()).select_from(Message).where(Message.ticket_id == ticket.id)
    )
    return db.scalar(query) or 0


def test_merge_keeps_messages_and_shows_in_both_histories(
    client: TestClient, db: Session, world: World
) -> None:
    source = make_ticket(db, world, title="Same problem again")
    target = world.ticket_a
    db.add_all(
        [
            Message(
                ticket_id=source.id,
                author_id=world.customer_a.id,
                visibility=MessageVisibility.PUBLIC,
                body="Any news?",
            ),
            Message(
                ticket_id=source.id,
                author_id=world.agent_a.id,
                visibility=MessageVisibility.INTERNAL,
                body="Duplicate of the A problem",
            ),
        ]
    )
    db.flush()
    login(client, "agent@t.example")
    response = _merge(client, source, target)
    assert response.status_code == 200, response.text
    assert response.json()["id"] == str(target.id)

    db.expire_all()
    assert _count(db, source) == 0
    assert _count(db, target) == 3  # two moved, plus the copied description
    copied = db.scalar(
        select(Message.body).where(
            Message.ticket_id == target.id, Message.body.like("Merged from%")
        )
    )
    assert copied is not None and "Same problem again" in copied
    merged = db.get(Ticket, source.id)
    assert merged is not None
    assert merged.status == TicketStatus.CLOSED
    assert merged.merged_into_id == target.id
    assert history(client, source.id)[-1]["action"] == "ticket.merged_into"
    assert history(client, target.id)[-1]["action"] == "ticket.merged_from"
    detail = client.get(f"/api/tickets/{source.id}").json()
    assert detail["merged_into"]["number"] == target.display_number


def test_merge_only_tickets_of_one_requester(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = _merge(client, world.ticket_a, world.ticket_b)
    assert response.status_code == 400
    assert "same requester" in response.json()["detail"]


def test_cannot_merge_into_itself(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    assert _merge(client, world.ticket_a, world.ticket_a).status_code == 400


def test_cannot_merge_twice(client: TestClient, db: Session, world: World) -> None:
    source = make_ticket(db, world)
    login(client, "admin@t.example")
    assert _merge(client, source, world.ticket_a).status_code == 200
    assert _merge(client, source, world.ticket_a).status_code == 400


def test_merge_needs_the_merge_right(
    client: TestClient, db: Session, world: World
) -> None:
    source = make_ticket(db, world)
    world.agent_a.staff_role = StaffRole(
        name="Editor", permissions={"tickets": ["update"]}
    )
    db.flush()
    login(client, "agent@t.example")
    assert _merge(client, source, world.ticket_a).status_code == 403


def test_merge_candidates_are_open_tickets_of_the_same_requester(
    client: TestClient, db: Session, world: World
) -> None:
    other = make_ticket(db, world, title="Other A ticket")
    make_ticket(db, world, title="Closed one", status=TicketStatus.CLOSED)
    login(client, "agent@t.example")
    response = client.get(f"/api/tickets/{world.ticket_a.id}/merge-candidates")
    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [str(other.id)]
