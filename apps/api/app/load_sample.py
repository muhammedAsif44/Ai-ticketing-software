"""Add many sample tickets to the development database, to try lists at scale.

    uv run python -m app.load_sample          # 10,000 tickets
    uv run python -m app.load_sample 2000     # another count

Refuses to run in production. Tickets go to existing active projects and are
raised by the customer's first contact (or the first admin).
"""

import random
import sys
from datetime import timedelta

from sqlalchemy import insert, select

from app.core import clock
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import Contact, Project, Ticket, User
from app.models.enums import (
    TicketPriority,
    TicketSource,
    TicketStatus,
    TicketType,
    UserRole,
)

THINGS = [
    "Login",
    "Checkout",
    "Search",
    "Report",
    "Upload",
    "Invoice",
    "Profile",
    "Dashboard",
    "Export",
    "Payment",
    "Sign-up",
    "Notification",
    "Map",
    "Cart",
]
PROBLEMS = [
    "fails on Android",
    "is slow",
    "shows error 500",
    "crashes on start",
    "loses data",
    "times out",
    "looks broken on iPhone",
    "needs a CSV option",
    "sends the wrong email",
    "does not load",
    "rejects valid input",
]


def main(count: int) -> None:
    if get_settings().environment == "production":
        raise SystemExit("Not in production.")
    rng = random.Random(42)
    now = clock.utcnow()
    with SessionLocal() as db:
        projects = list(db.scalars(select(Project).where(Project.is_active)))
        admin = db.scalar(select(User).where(User.role == UserRole.ADMIN))
        if not projects or admin is None:
            raise SystemExit("Seed the database first: uv run python -m app.seed")
        raisers = {}
        for project in projects:
            contact = db.scalar(
                select(Contact).where(Contact.customer_id == project.customer_id)
            )
            raisers[project.id] = contact.user_id if contact else admin.id
        staff = list(db.scalars(select(User.id).where(User.role != UserRole.CUSTOMER)))
        rows: list[dict[str, object]] = []
        for i in range(count):
            project = rng.choice(projects)
            created = now - timedelta(minutes=rng.randint(0, 60 * 24 * 120))
            status = rng.choice(list(TicketStatus))
            priority = rng.choice(list(TicketPriority))
            owned = status != TicketStatus.NEW
            rows.append(
                {
                    "title": f"{rng.choice(THINGS)} {rng.choice(PROBLEMS)} #{i + 1}",
                    "description": "Sample ticket for testing lists. "
                    f"{rng.choice(PROBLEMS).capitalize()} since the last update.",
                    "type": rng.choice(list(TicketType)),
                    "priority": priority,
                    "status": status,
                    "source": TicketSource.PORTAL,
                    "project_id": project.id,
                    "created_by_id": raisers[project.id],
                    "owner_id": rng.choice(staff) if owned else None,
                    "created_at": created,
                    "updated_at": created + timedelta(minutes=rng.randint(0, 600)),
                    "due_at": created + timedelta(hours=rng.choice([4, 16, 40, 80])),
                }
            )
        for start in range(0, len(rows), 1000):
            db.execute(insert(Ticket), rows[start : start + 1000])
        db.commit()
    print(f"Added {count} sample tickets.")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 10_000)
