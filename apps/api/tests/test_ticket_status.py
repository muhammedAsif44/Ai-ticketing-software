"""Status moves: every allowed and every blocked move, enforced in one service."""

import itertools

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import StaffRole, Ticket
from app.models.enums import TicketStatus as S
from app.services import tickets as tickets_service
from app.services.errors import RuleError
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import make_ticket

ALLOWED = {
    (S.NEW, S.ASSIGNED),
    (S.NEW, S.CLOSED),
    (S.ASSIGNED, S.IN_PROGRESS),
    (S.ASSIGNED, S.CLOSED),
    (S.IN_PROGRESS, S.WAITING_CUSTOMER),
    (S.IN_PROGRESS, S.RESOLVED),
    (S.WAITING_CUSTOMER, S.IN_PROGRESS),
    (S.WAITING_CUSTOMER, S.RESOLVED),
    (S.RESOLVED, S.CLOSED),
    (S.RESOLVED, S.IN_PROGRESS),
    (S.CLOSED, S.IN_PROGRESS),
}
BLOCKED = sorted(set(itertools.permutations(S, 2)) - ALLOWED)
LABEL = {
    S.NEW: "New",
    S.ASSIGNED: "Assigned",
    S.IN_PROGRESS: "In progress",
    S.WAITING_CUSTOMER: "Waiting on customer",
    S.RESOLVED: "Resolved",
    S.CLOSED: "Closed",
}


def _move(client: TestClient, ticket: Ticket, status: str):
    return client.post(
        f"/api/tickets/{ticket.id}/status",
        headers=csrf(client),
        json={"status": status},
    )


def test_eleven_moves_are_allowed_and_nineteen_blocked() -> None:
    assert len(ALLOWED) == 11
    assert len(BLOCKED) == 19


@pytest.mark.parametrize(("start", "target"), sorted(ALLOWED))
def test_allowed_move(
    client: TestClient, db: Session, world: World, start: S, target: S
) -> None:
    ticket = make_ticket(db, world, status=start, owner=world.agent_a)
    login(client, "agent@t.example")
    response = _move(client, ticket, target)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == target


@pytest.mark.parametrize(("start", "target"), BLOCKED)
def test_blocked_move(
    client: TestClient, db: Session, world: World, start: S, target: S
) -> None:
    ticket = make_ticket(db, world, status=start, owner=world.agent_a)
    login(client, "agent@t.example")
    response = _move(client, ticket, target)
    assert response.status_code == 400
    assert response.json()["detail"] == (
        f"A ticket cannot move from {LABEL[start]} to {LABEL[target]}."
    )


def test_assigned_needs_an_owner(client: TestClient, db: Session, world: World) -> None:
    ticket = make_ticket(db, world, status=S.NEW)
    login(client, "agent@t.example")
    response = _move(client, ticket, S.ASSIGNED)
    assert response.status_code == 400
    assert response.json()["detail"] == "Choose an owner first."


def test_reopening_works_without_an_owner(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.CLOSED)
    login(client, "agent@t.example")
    assert _move(client, ticket, S.IN_PROGRESS).status_code == 200


def test_customers_cannot_change_status(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    assert _move(client, world.ticket_a, S.CLOSED).status_code == 403


def test_role_without_edit_right_cannot_change_status(
    client: TestClient, db: Session, world: World
) -> None:
    world.agent_a.staff_role = StaffRole(
        name="Reader", permissions={"tickets": ["read"]}
    )
    db.flush()
    login(client, "agent@t.example")
    assert _move(client, world.ticket_a, S.CLOSED).status_code == 403


def test_status_is_read_again_before_a_move(db: Session, world: World) -> None:
    # Someone else resolved the ticket a moment ago; this copy is out of date.
    ticket = make_ticket(db, world, status=S.IN_PROGRESS, owner=world.agent_a)
    db.execute(update(Ticket).where(Ticket.id == ticket.id).values(status=S.RESOLVED))
    with pytest.raises(RuleError, match="from Resolved to Waiting on customer"):
        tickets_service.change_status(db, world.agent_a, ticket, S.WAITING_CUSTOMER)


def test_detail_lists_the_moves_this_person_may_make(
    client: TestClient, db: Session, world: World
) -> None:
    unowned = make_ticket(db, world, status=S.NEW)
    owned = make_ticket(db, world, status=S.NEW, owner=world.agent_a)
    login(client, "agent@t.example")
    assert client.get(f"/api/tickets/{unowned.id}").json()["allowed_statuses"] == [
        "CLOSED"
    ]
    assert client.get(f"/api/tickets/{owned.id}").json()["allowed_statuses"] == [
        "ASSIGNED",
        "CLOSED",
    ]
    login(client, "a@company-a.example")
    assert client.get(f"/api/tickets/{owned.id}").json()["allowed_statuses"] == []
