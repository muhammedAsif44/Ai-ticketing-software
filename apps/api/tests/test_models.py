"""The database itself enforces the important rules, not only the Python code."""

from collections.abc import Callable

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Customer, Project, Rating, Ticket, User
from app.models.enums import (
    TicketPriority,
    TicketSource,
    TicketStatus,
    TicketType,
    UserRole,
)
from app.schemas.custom_fields import CustomFields

MakeTicket = Callable[[], Ticket]


@pytest.fixture
def user(db: Session) -> User:
    u = User(email="agent@example.test", full_name="Test Agent", role=UserRole.AGENT)
    db.add(u)
    db.flush()
    return u


@pytest.fixture
def make_ticket(db: Session, user: User) -> MakeTicket:
    project = Project(customer=Customer(name="Test Co"), name="Test Project")
    db.add(project)

    def make() -> Ticket:
        ticket = Ticket(
            title="Something broke",
            description="Details",
            type=TicketType.BUG,
            priority=TicketPriority.HIGH,
            source=TicketSource.MANUAL,
            project=project,
            created_by=user,
        )
        db.add(ticket)
        db.flush()
        return ticket

    return make


def assert_rejected(db: Session, sql: str, params: dict[str, object]) -> None:
    """Run SQL inside a savepoint and expect the database to refuse it."""
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text(sql), params)


def test_email_is_unique_ignoring_case(db: Session, user: User) -> None:
    db.add(User(email="AGENT@Example.TEST", full_name="Copy", role=UserRole.AGENT))
    with pytest.raises(IntegrityError):
        db.flush()


def test_new_ticket_gets_defaults_and_number(make_ticket: MakeTicket) -> None:
    first = make_ticket()
    second = make_ticket()

    assert first.number >= 1001
    assert second.number == first.number + 1
    assert first.display_number == f"TKT-{first.number}"
    assert first.status == TicketStatus.NEW
    assert first.reopen_count == 0
    assert first.custom_fields == {}


def test_invalid_status_is_rejected_by_database(
    db: Session, make_ticket: MakeTicket
) -> None:
    ticket = make_ticket()
    assert_rejected(
        db,
        "UPDATE tickets SET status = 'DONE' WHERE id = :id",
        {"id": ticket.id},
    )


def test_ticket_cannot_be_merged_into_itself(
    db: Session, make_ticket: MakeTicket
) -> None:
    ticket = make_ticket()
    assert_rejected(
        db,
        "UPDATE tickets SET merged_into_id = id WHERE id = :id",
        {"id": ticket.id},
    )


@pytest.mark.parametrize("score", [0, 6])
def test_rating_must_be_1_to_5(
    db: Session, make_ticket: MakeTicket, user: User, score: int
) -> None:
    ticket = make_ticket()
    db.add(Rating(ticket_id=ticket.id, rated_by_id=user.id, score=score))
    with pytest.raises(IntegrityError):
        db.flush()


def test_only_one_rating_per_ticket(
    db: Session, make_ticket: MakeTicket, user: User
) -> None:
    ticket = make_ticket()
    db.add(Rating(ticket_id=ticket.id, rated_by_id=user.id, score=4))
    db.flush()
    db.add(Rating(ticket_id=ticket.id, rated_by_id=user.id, score=5))
    with pytest.raises(IntegrityError):
        db.flush()


def test_custom_fields_accept_simple_values() -> None:
    fields = CustomFields.model_validate({"order_id": "A-1", "count": 3, "vip": True})
    assert fields.root == {"order_id": "A-1", "count": 3, "vip": True}


@pytest.mark.parametrize(
    "bad",
    [
        {"Order ID": "x"},  # key must be lower_snake_case
        {"nested": {"a": 1}},  # no nested objects
        {"tags": ["a", "b"]},  # no lists
        {f"f{i}": i for i in range(51)},  # max 50 fields
        {"note": "x" * 1001},  # text max 1000 characters
    ],
)
def test_custom_fields_reject_bad_shapes(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        CustomFields.model_validate(bad)
