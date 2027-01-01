"""Ticket numbers: the year, searching, and old emails."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

from app.models import ActivityLog, Notification, Ticket, User
from app.models.enums import RequestType, UserRole
from app.schemas.ticket import TicketCreate
from app.services import tickets as tickets_service
from tests.auth_helpers import World, login
from tests.conftest import TEST_URL
from tests.ticket_helpers import make_ticket

BODY = TicketCreate(title="Help", description="x", request_type=RequestType.INCIDENT)


@pytest.mark.parametrize(
    ("moment", "year"),
    [
        # Dubai is UTC+4: the new year starts at 20:00 UTC.
        (datetime(2026, 12, 31, 19, 59, 59, tzinfo=UTC), 2026),
        (datetime(2026, 12, 31, 20, 0, 0, tzinfo=UTC), 2027),
    ],
)
def test_year_follows_the_configured_time_zone(
    db: Session,
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    moment: datetime,
    year: int,
) -> None:
    monkeypatch.setattr("app.core.clock.utcnow", lambda: moment)
    first = tickets_service.create_ticket(db, world.customer_a, BODY)
    second = tickets_service.create_ticket(db, world.customer_a, BODY)
    assert first.display_number == f"IT-{year}-{first.number}"
    assert second.number == first.number + 1  # never restarts


def test_every_way_to_write_a_number_finds_the_ticket(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, title="Printer")
    ticket.number_year = 2026
    db.flush()
    other = make_ticket(db, world, title="Other")
    login(client, "agent@t.example")
    n = ticket.number

    def search(text: str) -> list[str]:
        found = client.get("/api/tickets", params={"search": text})
        assert found.status_code == 200, found.text
        return [t["title"] for t in found.json()["items"]]

    for text in (f"{n}", f"IT-2026-{n}", f"TKT-{n}", f" it-2026-{n} ", f"tkt-{n}"):
        assert search(text) == ["Printer"], text
        picker = client.get(
            f"/api/tickets/{other.id}/merge-candidates", params={"search": text}
        )
        assert [t["title"] for t in picker.json()] == ["Printer"], text
    for text in (f"IT-2025-{n}", f"XX-{n}", "²", "9" * 30, "IT-", "%"):
        assert search(text) == [], text


def test_two_tickets_at_the_same_moment_get_different_numbers() -> None:
    """Two real connections, as two API workers would have."""
    engine = create_engine(TEST_URL)
    both_ready = Barrier(2, timeout=10)

    def raise_ticket(user_id: object) -> str:
        with Session(engine) as session:
            user = session.get_one(User, user_id)
            both_ready.wait()
            ticket = tickets_service.create_ticket(session, user, BODY)
            both_ready.wait()  # neither has saved yet
            session.commit()
            return ticket.display_number

    with Session(engine) as setup:
        user = User(email="twin@t.example", full_name="Twin", role=UserRole.CUSTOMER)
        setup.add(user)
        setup.commit()
        user_id = user.id
    try:
        with ThreadPoolExecutor(2) as pool:
            numbers = list(pool.map(raise_ticket, [user_id, user_id]))
        assert len(set(numbers)) == 2
    finally:  # these rows were really saved, so remove them
        with Session(engine) as cleanup:
            mine = Ticket.created_by_id == user_id
            cleanup.execute(delete(ActivityLog).where(ActivityLog.actor_id == user_id))
            cleanup.execute(delete(Notification).where(Notification.user_id == user_id))
            cleanup.execute(delete(Ticket).where(mine))
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()
        engine.dispose()
