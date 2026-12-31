"""Departments, locations, teams and their members."""

import pytest
from fastapi.testclient import TestClient

from tests.auth_helpers import World, csrf, login


@pytest.fixture
def admin(client: TestClient, world: World) -> TestClient:
    login(client, "admin@t.example")
    return client


def _post(client: TestClient, url: str, body: dict[str, object]):
    return client.post(url, headers=csrf(client), json=body)


def _patch(client: TestClient, url: str, body: dict[str, object]):
    return client.patch(url, headers=csrf(client), json=body)


@pytest.mark.parametrize("url", ["/api/departments", "/api/locations", "/api/teams"])
def test_add_rename_and_deactivate(admin: TestClient, url: str) -> None:
    created = _post(admin, url, {"name": " Finance "})
    assert created.status_code == 201, created.text
    assert created.json()["name"] == "Finance"
    assert _post(admin, url, {"name": "FINANCE"}).status_code == 409

    item = f"{url}/{created.json()['id']}"
    renamed = _patch(admin, item, {"name": "Accounts", "is_active": False})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Accounts"
    active = [e["name"] for e in admin.get(url).json()["items"]]
    assert "Accounts" not in active
    every = admin.get(url, params={"status": "all", "search": "acc"}).json()
    assert [e["name"] for e in every["items"]] == ["Accounts"]


def test_team_members(admin: TestClient, world: World) -> None:
    url = f"/api/teams/{world.team_b.id}/members"
    added = _post(admin, url, {"user_id": str(world.agent_a.id)})
    assert added.status_code == 200
    assert [m["full_name"] for m in added.json()["members"]] == ["Agent"]
    assert _post(admin, url, {"user_id": str(world.agent_a.id)}).status_code == 409
    assert _post(admin, url, {"user_id": str(world.customer_a.id)}).status_code == 400

    # The new member sees the team's tickets, until removed.
    login(admin, "agent@t.example")
    assert admin.get(f"/api/tickets/{world.ticket_b.id}").status_code == 200
    login(admin, "admin@t.example")
    removed = admin.delete(f"{url}/{world.agent_a.id}", headers=csrf(admin))
    assert removed.status_code == 204
    login(admin, "agent@t.example")
    assert admin.get(f"/api/tickets/{world.ticket_b.id}").status_code == 404


def test_support_engineer_may_look_but_not_change(
    client: TestClient, world: World
) -> None:
    login(client, "agent@t.example")
    assert client.get("/api/teams").status_code == 200
    assert _post(client, "/api/departments", {"name": "X"}).status_code == 403


def test_requester_gets_options_without_teams(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    assert client.get("/api/departments").status_code == 403
    assert client.get("/api/organisation/options").json()["teams"] == []
    login(client, "agent@t.example")
    teams = client.get("/api/organisation/options").json()["teams"]
    assert [t["name"] for t in teams] == ["Team A", "Team B"]
