"""Sample data for local development.

Run: uv run python -m app.seed
Safe to run twice: if the admin user already exists, no new rows are added
(the sample users' passwords are reset to the dev password).
Refuses to run when ENVIRONMENT=production.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import (
    ActivityLog,
    Department,
    Location,
    Message,
    Notification,
    Rating,
    SavedReply,
    StaffRole,
    Tag,
    Team,
    Ticket,
    User,
)
from app.models.enums import (
    MessageVisibility,
    TicketPriority,
    TicketScope,
    TicketSource,
    TicketStatus,
    TicketType,
    UserRole,
)
from app.schemas.custom_fields import CustomFields

ADMIN_EMAIL = "admin@ticketing.example"
SAMPLE_EMAILS = (
    ADMIN_EMAIL,
    "rahul@ticketing.example",
    "sara@ticketing.example",
    "john@acme.example",
    "mary@globex.example",
)
# Local development only. Every sample user gets this simple password.
DEV_PASSWORD = "password123"

# Rough sample due times. Real business-hour maths comes in Step 5.
DUE_AFTER = {
    TicketPriority.CRITICAL: timedelta(hours=8),
    TicketPriority.HIGH: timedelta(days=2),
    TicketPriority.MEDIUM: timedelta(days=5),
    TicketPriority.LOW: None,
}


@dataclass
class SampleTicket:
    title: str
    team: Team | None
    created_by: User
    priority: TicketPriority
    status: TicketStatus
    type: TicketType
    source: TicketSource
    days_ago: int
    owner: User | None = None
    tags: tuple[Tag, ...] = ()
    reopen_count: int = 0
    custom_fields: dict[str, str | int | float | bool | None] | None = None


def seed(db: Session) -> bool:
    """Add the sample data. Returns False if it was already there."""
    existing = db.scalar(
        select(User).where(func.lower(User.email) == ADMIN_EMAIL.lower())
    )
    if existing is not None:
        set_dev_passwords(db)
        db.commit()
        return False

    now = datetime.now(UTC)

    # --- People ---
    admin = User(email=ADMIN_EMAIL, full_name="Aisha Admin", role=UserRole.ADMIN)
    rahul = User(
        email="rahul@ticketing.example", full_name="Rahul Nair", role=UserRole.AGENT
    )
    sara = User(
        email="sara@ticketing.example", full_name="Sara Khan", role=UserRole.AGENT
    )
    john = User(
        email="john@acme.example", full_name="John Miller", role=UserRole.CUSTOMER
    )
    mary = User(
        email="mary@globex.example", full_name="Mary Lopez", role=UserRole.CUSTOMER
    )
    db.add_all([admin, rahul, sara, john, mary])

    # --- Departments, locations, teams ---
    finance, events = (Department(name=n) for n in ("Finance", "Events"))
    head_office, stadium = (Location(name=n) for n in ("Head Office", "Stadium"))
    helpdesk = Team(name="IT Helpdesk", members=[rahul])
    network = Team(name="Network Team", members=[rahul, sara])
    db.add_all([finance, events, head_office, stadium, helpdesk, network])
    # A role with every ticket in view, without admin rights.
    db.add(
        StaffRole(
            name="Helpdesk manager",
            description="Sees every ticket, assigns teams and watches progress.",
            ticket_scope=TicketScope.ALL,
            permissions={
                "tickets": ["read", "create", "update", "delete"],
                "internal_notes": ["read", "create"],
                "organisation": ["read", "update"],
                "users": ["read"],
                "settings": ["read"],
            },
        )
    )
    db.flush()
    john.department_id, john.location_id = finance.id, head_office.id
    mary.department_id, mary.location_id = events.id, stadium.id

    # --- Tags ---
    login, payment, ui, performance = (
        Tag(name=n) for n in ("login", "payment", "ui", "performance")
    )
    db.add_all([login, payment, ui, performance])

    # --- Tickets: a mix of every status and priority ---
    P, S, T, Src = TicketPriority, TicketStatus, TicketType, TicketSource
    samples = [
        SampleTicket("Users cannot log in", helpdesk, john, P.CRITICAL, S.NEW,
                     T.BUG, Src.PORTAL, 0, tags=(login,)),
        SampleTicket("Payment page shows error 500", helpdesk, john, P.HIGH,
                     S.ASSIGNED, T.BUG, Src.EMAIL, 1, owner=rahul,
                     tags=(payment,), custom_fields={"order_id": "A-5521"}),
        SampleTicket("Add export to CSV", helpdesk, john, P.LOW, S.IN_PROGRESS,
                     T.FEATURE_REQUEST, Src.PORTAL, 6, owner=rahul),
        SampleTicket("How do I reset a user password?", helpdesk, john, P.MEDIUM,
                     S.WAITING_CUSTOMER, T.SUPPORT_QUESTION, Src.PORTAL, 3,
                     owner=rahul, tags=(login,)),
        SampleTicket("Dashboard loads slowly", helpdesk, rahul, P.MEDIUM,
                     S.RESOLVED, T.BUG, Src.MANUAL, 9, owner=rahul,
                     tags=(performance,)),
        SampleTicket("App crashes on startup (Android 15)", network, mary,
                     P.CRITICAL, S.IN_PROGRESS, T.BUG, Src.PORTAL, 2, owner=sara,
                     custom_fields={"app_version": "3.2.1", "device_count": 40}),
        SampleTicket("Dark mode colours are wrong", network, mary, P.LOW,
                     S.CLOSED, T.BUG, Src.PORTAL, 20, owner=sara, tags=(ui,)),
        SampleTicket("Push notifications arrive late", network, mary, P.HIGH,
                     S.IN_PROGRESS, T.BUG, Src.EMAIL, 8, owner=rahul,
                     reopen_count=1),  # reopened once, and now overdue
        SampleTicket("Add Apple Pay", network, sara, P.MEDIUM, S.NEW,
                     T.FEATURE_REQUEST, Src.MANUAL, 1, tags=(payment,)),
        SampleTicket("Login button does nothing", helpdesk, john, P.HIGH,
                     S.CLOSED, T.BUG, Src.PORTAL, 0, owner=rahul, tags=(login,)),
    ]  # fmt: skip

    tickets: list[Ticket] = []
    for s in samples:
        created_at = now - timedelta(days=s.days_ago, hours=2)
        due_after = DUE_AFTER[s.priority]
        done = s.status in (S.RESOLVED, S.CLOSED)
        ticket = Ticket(
            title=s.title,
            description=f"{s.title}. Reported by {s.created_by.full_name}.",
            type=s.type,
            priority=s.priority,
            status=s.status,
            source=s.source,
            team=s.team,
            department_id=s.created_by.department_id,
            location_id=s.created_by.location_id,
            owner=s.owner,
            created_by=s.created_by,
            tags=list(s.tags),
            reopen_count=s.reopen_count,
            # Validate before storing: the JSONB column itself accepts anything.
            custom_fields=CustomFields.model_validate(s.custom_fields or {}).root,
            due_at=created_at + due_after if due_after else None,
            resolved_at=created_at + timedelta(days=1) if done else None,
            closed_at=created_at + timedelta(days=2) if s.status == S.CLOSED else None,
            created_at=created_at,
        )
        tickets.append(ticket)
    db.add_all(tickets)

    # The last ticket is a duplicate of the first one.
    duplicate, original = tickets[9], tickets[0]
    duplicate.merged_into = original
    # Helper on the crash ticket, in addition to the owner.
    tickets[5].assignees = [rahul]
    db.flush()  # sends the INSERTs so ids and ticket numbers exist

    # --- Conversation on ticket 2 (payment error) ---
    payment_ticket = tickets[1]
    db.add_all(
        [
            Message(
                ticket_id=payment_ticket.id,
                author_id=john.id,
                visibility=MessageVisibility.PUBLIC,
                body="Customers see error 500 when they pay by card.",
            ),
            Message(
                ticket_id=payment_ticket.id,
                author_id=rahul.id,
                visibility=MessageVisibility.PUBLIC,
                body="Thanks John, we are looking into it now.",
            ),
            Message(
                ticket_id=payment_ticket.id,
                author_id=rahul.id,
                visibility=MessageVisibility.INTERNAL,
                body="Staff only: the payment gateway API key expired last night.",
            ),
        ]
    )

    # --- History, rating, saved reply, notification ---
    db.add_all(
        ActivityLog(
            ticket_id=t.id,
            actor_id=t.created_by_id,
            action="ticket.created",
            details={"number": t.display_number},
            created_at=t.created_at,
        )
        for t in tickets
    )
    db.add(Rating(ticket_id=tickets[6].id, rated_by_id=mary.id, score=5,
                  comment="Fixed quickly, thank you."))  # fmt: skip
    db.add(
        SavedReply(
            title="Need more details",
            body="Could you send a screenshot and the steps to repeat the problem?",
            created_by_id=rahul.id,
            is_shared=True,
        )
    )
    db.add(
        Notification(
            user_id=rahul.id,
            ticket_id=payment_ticket.id,
            kind="ticket.assigned",
            title=f"{payment_ticket.display_number} was assigned to you",
        )
    )
    db.flush()
    set_dev_passwords(db)
    db.commit()
    return True


def set_dev_passwords(db: Session) -> int:
    """Set every sample user's password to the dev password (local use only)."""
    users = db.scalars(
        select(User).where(func.lower(User.email).in_(SAMPLE_EMAILS))
    ).all()
    for user in users:
        user.password_hash = hash_password(DEV_PASSWORD)
    return len(users)


def main() -> None:
    if get_settings().environment == "production":
        raise SystemExit("Refusing to add sample data in production.")
    with SessionLocal() as db:
        if seed(db):
            print("Sample data added.")
        else:
            print("Sample data already exists. No new rows added.")
        print(f"Sample users: {', '.join(SAMPLE_EMAILS)}")
        print(f"Password for all of them: {DEV_PASSWORD}")


if __name__ == "__main__":
    main()
