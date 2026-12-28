"""Customer portal: confirm the fix, reopen, rate, and replies that move status."""

from collections.abc import Iterator
from typing import cast

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.enums import TicketStatus
from app.services.storage import MemoryStorage, get_storage
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import history, make_ticket

S = TicketStatus


@pytest.fixture(autouse=True)
def storage() -> Iterator[MemoryStorage]:
    memory = MemoryStorage()
    app.dependency_overrides[get_storage] = lambda: memory
    yield memory
    app.dependency_overrides.pop(get_storage, None)


def _post(client: TestClient, url: str, body: object = None):
    return client.post(url, headers=csrf(client), json=body or {})


def test_customer_confirms_the_fix(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.RESOLVED, owner=world.agent_a)
    login(client, "a@company-a.example")
    response = _post(client, f"/api/tickets/{ticket.id}/confirm")
    assert response.status_code == 200
    assert response.json()["status"] == "CLOSED"
    login(client, "agent@t.example")
    entry = history(client, ticket.id)[-1]
    assert entry["summary"] == "Status: Resolved → Closed"
    actor = cast(dict[str, object], entry["actor"])
    assert actor["full_name"] == world.customer_a.full_name


def test_only_a_fixed_ticket_can_be_confirmed(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.IN_PROGRESS, owner=world.agent_a)
    login(client, "a@company-a.example")
    response = _post(client, f"/api/tickets/{ticket.id}/confirm")
    assert response.status_code == 400
    assert (
        response.json()["detail"] == "Only a ticket marked as fixed can be confirmed."
    )


def test_customer_reopens_with_a_reason(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.CLOSED, owner=world.agent_a)
    login(client, "a@company-a.example")
    url = f"/api/tickets/{ticket.id}/reopen"
    response = _post(client, url, {"reason": "It broke again today."})
    assert response.status_code == 200
    assert response.json()["status"] == "IN_PROGRESS"
    assert response.json()["reopen_count"] == 1
    bodies = [
        m["body"] for m in client.get(f"/api/tickets/{ticket.id}/messages").json()
    ]
    assert bodies == ["It broke again today."]
    assert _post(client, url).status_code == 400  # already open


def test_staff_and_other_companies_cannot_use_portal_actions(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.RESOLVED, owner=world.agent_a)
    login(client, "agent@t.example")
    assert _post(client, f"/api/tickets/{ticket.id}/confirm").status_code == 403
    login(client, "b@company-b.example")
    assert _post(client, f"/api/tickets/{ticket.id}/confirm").status_code == 404


def test_rating_after_close_and_only_once(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.RESOLVED, owner=world.agent_a)
    login(client, "a@company-a.example")
    url = f"/api/tickets/{ticket.id}/rating"
    assert _post(client, url, {"score": 5}).status_code == 400  # not closed yet
    _post(client, f"/api/tickets/{ticket.id}/confirm")
    assert _post(client, url, {"score": 6}).status_code == 422
    response = _post(client, url, {"score": 4, "comment": " Quick fix, thanks "})
    assert response.status_code == 200
    assert response.json()["rating"]["score"] == 4
    assert response.json()["rating"]["comment"] == "Quick fix, thanks"
    assert _post(client, url, {"score": 5}).status_code == 409
    login(client, "agent@t.example")
    assert history(client, ticket.id)[-1]["summary"] == "Rated 4 out of 5"


def test_customer_reply_while_waiting_moves_ticket_back(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.WAITING_CUSTOMER, owner=world.agent_a)
    login(client, "a@company-a.example")
    response = client.post(
        f"/api/tickets/{ticket.id}/messages",
        headers=csrf(client),
        data={"body": "Here is the screenshot you asked for."},
    )
    assert response.status_code == 201
    detail = client.get(f"/api/tickets/{ticket.id}").json()
    assert detail["status"] == "IN_PROGRESS"


def test_staff_reply_while_waiting_keeps_status(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=S.WAITING_CUSTOMER, owner=world.agent_a)
    login(client, "agent@t.example")
    client.post(
        f"/api/tickets/{ticket.id}/messages",
        headers=csrf(client),
        data={"body": "Any news?"},
    )
    assert (
        client.get(f"/api/tickets/{ticket.id}").json()["status"] == "WAITING_CUSTOMER"
    )
