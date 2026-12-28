"""Test data and helpers for login and permission tests."""

from dataclasses import dataclass

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import Contact, Customer, Project, Ticket, User
from app.models.enums import TicketPriority, TicketSource, TicketType, UserRole
from app.routers.deps import CSRF_COOKIE

PASSWORD = "Correct-Horse-42"


@dataclass
class World:
    """Two companies with one project and one ticket each, plus staff."""

    admin: User
    agent_a: User  # team member on company A's project only
    customer_a: User
    customer_b: User
    disabled: User
    ticket_a: Ticket
    ticket_b: Ticket
    customer_a_company: Customer


def _user(db: Session, email: str, role: UserRole, active: bool = True) -> User:
    user = User(
        email=email,
        full_name=email.split("@")[0].title(),
        role=role,
        password_hash=hash_password(PASSWORD),
        is_active=active,
    )
    db.add(user)
    return user


def build_world(db: Session) -> World:
    admin = _user(db, "admin@t.example", UserRole.ADMIN)
    agent_a = _user(db, "agent@t.example", UserRole.AGENT)
    customer_a = _user(db, "a@company-a.example", UserRole.CUSTOMER)
    customer_b = _user(db, "b@company-b.example", UserRole.CUSTOMER)
    disabled = _user(db, "gone@t.example", UserRole.AGENT, active=False)

    company_a, company_b = Customer(name="Company A"), Customer(name="Company B")
    db.add_all(
        [
            Contact(customer=company_a, user=customer_a),
            Contact(customer=company_b, user=customer_b),
        ]
    )
    project_a = Project(customer=company_a, name="A App", members=[agent_a])
    project_b = Project(customer=company_b, name="B App")

    def ticket(project: Project, creator: User, title: str) -> Ticket:
        return Ticket(
            title=title,
            description="details",
            type=TicketType.BUG,
            priority=TicketPriority.HIGH,
            source=TicketSource.PORTAL,
            project=project,
            created_by=creator,
        )

    ticket_a = ticket(project_a, customer_a, "A problem")
    ticket_b = ticket(project_b, customer_b, "B secret problem")
    db.add_all([project_a, project_b, ticket_a, ticket_b])
    db.flush()
    return World(
        admin=admin,
        agent_a=agent_a,
        customer_a=customer_a,
        customer_b=customer_b,
        disabled=disabled,
        ticket_a=ticket_a,
        ticket_b=ticket_b,
        customer_a_company=company_a,
    )


# Return type left to inference: TestClient's Response class is internal.
def login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def csrf(client: TestClient) -> dict[str, str]:
    """The header the web app sends with every POST."""
    return {"X-CSRF-Token": client.cookies.get(CSRF_COOKIE) or ""}


SentEmail = tuple[str, str, str]  # (to, subject, body)


def token_from(body: str) -> str:
    """The one-time token from the link in an email body."""
    return body.split("token=")[1].split()[0]
