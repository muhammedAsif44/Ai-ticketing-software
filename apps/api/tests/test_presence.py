from fastapi.testclient import TestClient

from tests.auth_helpers import World, csrf, login


def _beat(client: TestClient, ticket_id: object, state: str):
    return client.post(
        f"/api/tickets/{ticket_id}/presence",
        headers=csrf(client),
        json={"state": state},
    )


def test_staff_see_who_else_is_on_the_ticket(client: TestClient, world: World) -> None:
    ticket = world.ticket_a.id
    login(client, "admin@t.example")
    assert _beat(client, ticket, "viewing").json() == []
    login(client, "agent@t.example")
    others = _beat(client, ticket, "replying").json()
    assert [(o["user"]["full_name"], o["state"]) for o in others] == [
        ("Admin", "viewing")
    ]
    login(client, "admin@t.example")
    others = _beat(client, ticket, "viewing").json()
    assert [(o["user"]["full_name"], o["state"]) for o in others] == [
        ("Agent", "replying")
    ]
    login(client, "agent@t.example")
    leave = client.delete(f"/api/tickets/{ticket}/presence", headers=csrf(client))
    assert leave.status_code == 204
    login(client, "admin@t.example")
    assert _beat(client, ticket, "viewing").json() == []


def test_customers_do_not_send_or_see_presence(
    client: TestClient, world: World
) -> None:
    login(client, "a@company-a.example")
    assert _beat(client, world.ticket_a.id, "viewing").status_code == 403
