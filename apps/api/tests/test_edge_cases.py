"""Edge cases: people whose access changes, odd input and merged tickets."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.email import OutboundEmail
from app.models.enums import TicketStatus as S
from app.models.ticket import Ticket
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import history, make_ticket

NOTE = "SECRET NOTE"


def _sign_in(client: TestClient, email: str) -> None:
    client.cookies.clear()
    assert login(client, email).status_code == 200


def _say(client: TestClient, ticket: Ticket, body: str, **form: object) -> None:
    response = client.post(
        f"/api/tickets/{ticket.id}/messages",
        headers=csrf(client),
        data={"body": body, **form},
    )
    assert response.status_code == 201, response.text


def _change_agent(client: TestClient, world: World, change: dict[str, object]) -> None:
    response = client.patch(
        f"/api/users/{world.agent_a.id}", headers=csrf(client), json=change
    )
    assert response.status_code == 200, response.text


def _bell(client: TestClient) -> list[str]:
    return [n["body"] for n in client.get("/api/notifications").json()["items"]]


def test_demoted_staff_lose_the_ticket_and_hear_nothing_more(
    client: TestClient, world: World, db: Session
) -> None:
    # A closed ticket keeps its owner, so this covers what release does not.
    open_ticket = make_ticket(db, world, status=S.IN_PROGRESS, owner=world.agent_a)
    closed = make_ticket(db, world, status=S.CLOSED, owner=world.agent_a)
    _sign_in(client, world.admin.email)
    _say(client, open_ticket, NOTE, visibility="INTERNAL")
    _say(client, closed, NOTE, visibility="INTERNAL")

    _change_agent(client, world, {"role": "CUSTOMER"})
    assert open_ticket.owner_id is None
    assert open_ticket.id in {
        t.id for t in db.scalars(select(Ticket).where(Ticket.owner_id.is_(None)))
    }
    assert "Owner: Agent → nobody" in [
        h["summary"] for h in history(client, open_ticket.id)
    ]

    _sign_in(client, world.customer_a.email)
    _say(client, open_ticket, "private follow-up")
    _say(client, closed, "private follow-up")
    emailed = db.scalars(
        select(OutboundEmail).where(OutboundEmail.user_id == world.agent_a.id)
    )
    assert not [e for e in emailed if "private follow-up" in e.body]

    _sign_in(client, world.agent_a.email)
    assert _bell(client) == []
    assert client.get("/api/notifications").json()["unread"] == 0


def test_deactivated_owner_leaves_the_ticket_unassigned(
    client: TestClient, world: World, db: Session
) -> None:
    ticket = make_ticket(db, world, status=S.IN_PROGRESS, owner=world.agent_a)
    _sign_in(client, world.admin.email)
    _change_agent(client, world, {"is_active": False})
    listed = client.get("/api/tickets", params={"view": "unassigned"}).json()
    assert str(ticket.id) in [t["id"] for t in listed["items"]]


def test_reopening_drops_an_owner_who_has_left(
    client: TestClient, world: World, db: Session
) -> None:
    ticket = make_ticket(db, world, status=S.CLOSED, owner=world.agent_a)
    _sign_in(client, world.admin.email)
    _change_agent(client, world, {"is_active": False})
    assert ticket.owner_id == world.agent_a.id  # history of who closed it stays

    _sign_in(client, world.customer_a.email)
    response = client.post(
        f"/api/tickets/{ticket.id}/reopen", headers=csrf(client), json={}
    )
    assert response.json()["owner"] is None


def test_new_owner_is_told_without_autoflush(
    client: TestClient, world: World, db: Session
) -> None:
    """The live app's sessions do not autoflush; the access check must cope."""
    db.autoflush = False
    ticket = make_ticket(db, world)
    _sign_in(client, world.admin.email)
    response = client.post(
        f"/api/tickets/{ticket.id}/assign",
        headers=csrf(client),
        json={"owner_id": str(world.agent_a.id)},
    )
    assert response.status_code == 200, response.text
    _sign_in(client, world.agent_a.email)
    assert client.get("/api/notifications").json()["unread"] == 1


@pytest.mark.parametrize(
    "path",
    [
        "/api/tickets?search=%00",
        "/api/tickets?tag=%00",
        "/api/tickets?page=1000000000000000000",
        "/api/users?search=%00",
        "/api/users?page=1000000000000000000",
    ],
)
def test_values_the_database_cannot_store_are_refused(
    client: TestClient, world: World, path: str
) -> None:
    _sign_in(client, world.admin.email)
    assert client.get(path).status_code == 400


def test_nul_in_a_new_ticket_is_refused(client: TestClient, world: World) -> None:
    _sign_in(client, world.admin.email)
    response = client.post(
        "/api/tickets",
        headers=csrf(client),
        json={"title": "a\x00b", "description": "d", "request_type": "INCIDENT"},
    )
    assert response.status_code == 400


def test_superscript_digit_search(client: TestClient, world: World) -> None:
    _sign_in(client, world.admin.email)
    assert client.get("/api/tickets", params={"search": "²"}).status_code == 200


def test_merged_tickets_are_frozen_and_point_to_the_final_one(
    client: TestClient, world: World, db: Session
) -> None:
    first, middle, last = (make_ticket(db, world, title=t) for t in "abc")
    _sign_in(client, world.admin.email)
    headers = csrf(client)
    for source, target in ((first, middle), (middle, last)):
        response = client.post(
            f"/api/tickets/{source.id}/merge",
            headers=headers,
            json={"target_id": str(target.id)},
        )
        assert response.status_code == 200, response.text

    url = f"/api/tickets/{first.id}"
    assert client.get(url).json()["merged_into"]["id"] == str(last.id)
    edit = client.patch(url, headers=headers, json={"priority": "LOW"})
    assign = client.post(
        f"{url}/assign", headers=headers, json={"owner_id": str(world.admin.id)}
    )
    assert (edit.status_code, assign.status_code) == (400, 400)
