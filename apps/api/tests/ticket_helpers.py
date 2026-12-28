"""Test data for ticket tests."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project, Ticket, User
from app.models.enums import (
    TicketPriority,
    TicketSource,
    TicketStatus,
    TicketType,
)
from tests.auth_helpers import World

# Tuesday 5 January 2027, 10:00 in Kolkata (the default business hours).
FIXED_NOW = datetime(2027, 1, 5, 4, 30, tzinfo=UTC)


def make_ticket(
    db: Session,
    world: World,
    *,
    status: TicketStatus = TicketStatus.NEW,
    owner: User | None = None,
    project: Project | None = None,
    priority: TicketPriority = TicketPriority.HIGH,
    title: str = "Problem",
) -> Ticket:
    ticket = Ticket(
        title=title,
        description="details",
        type=TicketType.BUG,
        priority=priority,
        source=TicketSource.PORTAL,
        status=status,
        project=project or world.ticket_a.project,
        owner=owner,
        created_by=world.customer_a,
        created_at=FIXED_NOW,
    )
    db.add(ticket)
    db.flush()
    return ticket


def when(value: str | None) -> datetime | None:
    """An API time (ISO 8601) as a datetime, to compare instants."""
    return None if value is None else datetime.fromisoformat(value)


def history(client: TestClient, ticket_id: object) -> list[dict[str, object]]:
    response = client.get(f"/api/tickets/{ticket_id}/history")
    assert response.status_code == 200, response.text
    return response.json()
