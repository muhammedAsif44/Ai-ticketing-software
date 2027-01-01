"""Test data and helpers for login and permission tests."""

from dataclasses import dataclass

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import Team, Ticket, User
from app.models.enums import RequestType, TicketPriority, TicketSource, UserRole
from app.routers.deps import CSRF_COOKIE

PASSWORD = "Correct-Horse-42"


@dataclass
class World:
    """Two teams with one ticket each, two requesters, plus staff."""

    admin: User
    agent_a: User  # member of team A only
    customer_a: User
    customer_b: User
    disabled: User
    ticket_a: Ticket
    ticket_b: Ticket
    team_a: Team
    team_b: Team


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

    team_a = Team(name="Team A", members=[agent_a])
    team_b = Team(name="Team B")

    def ticket(team: Team, creator: User, title: str) -> Ticket:
        return Ticket(
            title=title,
            description="details",
            request_type=RequestType.INCIDENT,
            priority=TicketPriority.HIGH,
            source=TicketSource.PORTAL,
            team=team,
            created_by=creator,
        )

    ticket_a = ticket(team_a, customer_a, "A problem")
    ticket_b = ticket(team_b, customer_b, "B secret problem")
    db.add_all([team_a, team_b, ticket_a, ticket_b])
    db.flush()
    return World(
        admin=admin,
        agent_a=agent_a,
        customer_a=customer_a,
        customer_b=customer_b,
        disabled=disabled,
        ticket_a=ticket_a,
        ticket_b=ticket_b,
        team_a=team_a,
        team_b=team_b,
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
