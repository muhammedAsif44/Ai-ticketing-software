from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import StaffRole
from tests.auth_helpers import World, csrf, login

URL = "/api/saved-replies"


def _create(client: TestClient, title: str, shared: bool = False) -> dict[str, Any]:
    body = {"title": title, "body": f"{title} text", "is_shared": shared}
    response = client.post(URL, headers=csrf(client), json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _may_share(db: Session, world: World) -> None:
    """Give the agent a role with the right to change settings."""
    world.agent_a.staff_role = StaffRole(
        name="Team lead",
        permissions={
            "tickets": ["read", "create", "update"],
            "settings": ["read", "update"],
        },
    )
    db.flush()


def test_own_and_shared_replies_are_listed(
    client: TestClient, world: World, db: Session
) -> None:
    _may_share(db, world)
    login(client, "agent@t.example")
    _create(client, "Private one")
    _create(client, "Reset password", shared=True)
    login(client, "admin@t.example")
    titles = [r["title"] for r in client.get(URL).json()]
    assert titles == ["Reset password"]
    assert [r["title"] for r in client.get(URL, params={"search": "RESET"}).json()] == [
        "Reset password"
    ]


def test_only_author_or_admin_can_change(
    client: TestClient, world: World, db: Session
) -> None:
    _may_share(db, world)
    login(client, "admin@t.example")
    admins = _create(client, "Admin answer", shared=True)
    login(client, "agent@t.example")
    body = {"title": "Changed", "body": "x", "is_shared": True}
    response = client.put(f"{URL}/{admins['id']}", headers=csrf(client), json=body)
    assert response.status_code == 400
    mine = _create(client, "Mine", shared=True)
    login(client, "admin@t.example")
    response = client.put(f"{URL}/{mine['id']}", headers=csrf(client), json=body)
    assert response.status_code == 200
    assert response.json()["title"] == "Changed"
    assert client.delete(f"{URL}/{mine['id']}", headers=csrf(client)).status_code == 204
    assert client.get(URL).json()[0]["title"] == "Admin answer"


def test_private_reply_is_hidden_from_others(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    secret = _create(client, "Mine only")
    login(client, "admin@t.example")
    response = client.delete(f"{URL}/{secret['id']}", headers=csrf(client))
    assert response.status_code == 404


def test_customers_cannot_use_saved_replies(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    assert client.get(URL).status_code == 403


def _reply(title: str, shared: bool) -> dict[str, Any]:
    return {"title": title, "body": "text", "is_shared": shared}


def test_sharing_needs_the_settings_right(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")  # built-in Support engineer: settings view only
    response = client.post(URL, headers=csrf(client), json=_reply("Hi", True))
    assert response.status_code == 400
    assert "share" in response.json()["detail"]
    mine = _create(client, "Hi")
    assert mine["can_edit"] is True
    url = f"{URL}/{mine['id']}"
    assert (
        client.put(url, headers=csrf(client), json=_reply("Hi", True)).status_code
        == 400
    )
    assert (
        client.put(url, headers=csrf(client), json=_reply("Hey", False)).status_code
        == 200
    )


def test_shared_reply_is_locked_without_the_right(
    client: TestClient, world: World, db: Session
) -> None:
    _may_share(db, world)
    login(client, "agent@t.example")
    shared = _create(client, "Team answer", shared=True)
    world.agent_a.staff_role = None  # back to Support engineer
    db.flush()
    assert client.get(URL).json()[0]["can_edit"] is False
    url = f"{URL}/{shared['id']}"
    body = _reply("Changed", False)
    assert client.put(url, headers=csrf(client), json=body).status_code == 400
    assert client.delete(url, headers=csrf(client)).status_code == 400
