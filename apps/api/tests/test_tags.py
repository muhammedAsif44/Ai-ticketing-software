"""The tag settings page: count, create, rename, merge, delete."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Tag, Ticket
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import history, make_ticket

USAGE = "/api/tags/usage"


def _send(client: TestClient, method: str, url: str, body: Any = None):
    return client.request(method, url, headers=csrf(client), json=body)


def _usage(client: TestClient, **params: str) -> dict[str, int]:
    items = client.get(USAGE, params=params).json()["items"]
    return {tag["name"]: tag["tickets"] for tag in items}


@pytest.fixture
def tagged(db: Session, world: World) -> tuple[Tag, Tag, list[Ticket]]:
    """Ticket 0 has both tags, ticket 1 only "log-in", ticket 2 only "login"."""
    old, kept = Tag(name="log-in"), Tag(name="login")
    tickets = [make_ticket(db, world, title=f"T{i}") for i in range(3)]
    for ticket, tags in zip(tickets, ([old, kept], [old], [kept]), strict=True):
        ticket.tags = tags
    db.flush()
    return old, kept, tickets


@pytest.fixture
def admin(client: TestClient, world: World) -> TestClient:
    login(client, "admin@t.example")
    return client


def test_list_shows_how_often_each_tag_is_used(
    admin: TestClient, tagged: tuple[Tag, Tag, list[Ticket]]
) -> None:
    created = _send(admin, "POST", "/api/tags", {"name": "  New   Tag "})
    assert created.status_code == 201
    assert created.json()["name"] == "new tag"
    assert _usage(admin) == {"log-in": 2, "login": 2, "new tag": 0}
    assert _usage(admin, search="LOG") == {"log-in": 2, "login": 2}
    again = _send(admin, "POST", "/api/tags", {"name": "NEW TAG"})
    assert again.status_code == 409


def test_rename_ignores_case_and_refuses_a_taken_name(
    admin: TestClient, tagged: tuple[Tag, Tag, list[Ticket]]
) -> None:
    old = tagged[0]
    taken = _send(admin, "PATCH", f"/api/tags/{old.id}", {"name": "LOGIN"})
    assert taken.status_code == 409
    assert "Merge" in taken.json()["detail"]
    renamed = _send(admin, "PATCH", f"/api/tags/{old.id}", {"name": "Sign In"})
    assert renamed.json() == {"id": str(old.id), "name": "sign in", "tickets": 2}


def test_merge_leaves_one_tag_per_ticket(
    admin: TestClient, tagged: tuple[Tag, Tag, list[Ticket]]
) -> None:
    old, kept, tickets = tagged
    merged = _send(
        admin, "POST", f"/api/tags/{old.id}/merge", {"target_id": str(kept.id)}
    )
    assert merged.status_code == 200, merged.text
    assert merged.json() == {"id": str(kept.id), "name": "login", "tickets": 3}
    for ticket in tickets:
        assert admin.get(f"/api/tickets/{ticket.id}").json()["tags"] == ["login"]
    assert _usage(admin) == {"login": 3}
    # History: on the tickets that changed, and only what changed.
    assert history(admin, tickets[0].id)[-1]["details"] == {
        "added": [],
        "removed": ["log-in"],
    }
    assert history(admin, tickets[1].id)[-1]["details"] == {
        "added": ["login"],
        "removed": ["log-in"],
    }
    assert history(admin, tickets[2].id) == []


def test_merge_needs_two_different_tags(
    admin: TestClient, tagged: tuple[Tag, Tag, list[Ticket]], world: World
) -> None:
    url = f"/api/tags/{tagged[0].id}/merge"
    itself = _send(admin, "POST", url, {"target_id": str(tagged[0].id)})
    assert itself.status_code == 400
    unknown = _send(admin, "POST", url, {"target_id": str(world.admin.id)})
    assert unknown.status_code == 404


def test_delete_takes_the_tag_off_its_tickets(
    admin: TestClient, tagged: tuple[Tag, Tag, list[Ticket]]
) -> None:
    old, _, tickets = tagged
    assert _send(admin, "DELETE", f"/api/tags/{old.id}").status_code == 204
    assert admin.get(f"/api/tickets/{tickets[1].id}").json()["tags"] == []
    assert history(admin, tickets[1].id)[-1]["summary"] == "Tags: removed log-in"
    assert _send(admin, "DELETE", f"/api/tags/{old.id}").status_code == 404


@pytest.mark.parametrize("email", ["a@company-a.example", "agent@t.example"])
def test_changes_need_the_right(
    client: TestClient, world: World, tagged: tuple[Tag, Tag, list[Ticket]], email: str
) -> None:
    old, kept, _ = tagged
    login(client, email)
    url = f"/api/tags/{old.id}"
    for method, target, body in (
        ("POST", "/api/tags", {"name": "x"}),
        ("PATCH", url, {"name": "x"}),
        ("POST", f"{url}/merge", {"target_id": str(kept.id)}),
        ("DELETE", url, None),
    ):
        assert _send(client, method, target, body).status_code == 403
