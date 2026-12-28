"""User accounts: the admin's list, edit, deactivate and reactivate."""

import uuid

from fastapi.testclient import TestClient

from app.main import app
from tests.auth_helpers import World, csrf, login


def _emails(client: TestClient, params: dict[str, str]) -> list[str]:
    """Emails in GET /api/users with these query parameters."""
    items = client.get("/api/users", params=params).json()["items"]
    return [u["email"] for u in items]


def _patch(client: TestClient, user_id: uuid.UUID, body: dict[str, object]):
    return client.patch(f"/api/users/{user_id}", headers=csrf(client), json=body)


# --- List ---


def test_list_is_paged(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.get("/api/users", params={"page_size": 2})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 4  # the disabled user is hidden by default
    assert len(body["items"]) == 2
    assert body["page"] == 1 and body["page_size"] == 2


def test_list_search_by_name_or_email(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    assert _emails(client, {"search": "company-b"}) == ["b@company-b.example"]
    assert _emails(client, {"search": "AGENT"}) == ["agent@t.example"]


def test_list_filters_by_role_and_status(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    agents = _emails(client, {"role": "AGENT", "status": "all"})
    assert agents == ["agent@t.example", "gone@t.example"]
    assert _emails(client, {"status": "inactive"}) == ["gone@t.example"]


def test_list_shows_company_and_invite_state(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    items = client.get("/api/users", params={"role": "CUSTOMER"}).json()["items"]
    company_a = next(u for u in items if u["email"] == "a@company-a.example")
    assert company_a["customer_name"] == "Company A"
    assert company_a["has_password"] is True
    admin = client.get("/api/users", params={"role": "ADMIN"}).json()["items"][0]
    assert admin["customer_name"] is None


def test_agent_cannot_edit_users(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    assert _patch(client, world.customer_a.id, {"full_name": "X"}).status_code == 403


# --- Edit ---


def test_admin_renames_user(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = _patch(client, world.agent_a.id, {"full_name": "  Ada Agent "})
    assert response.status_code == 200
    assert response.json()["full_name"] == "Ada Agent"
    empty = _patch(client, world.agent_a.id, {"full_name": ""})
    assert empty.status_code == 422
    assert empty.json()["detail"][0]["msg"] == "Full name cannot be empty."


def test_unknown_user_is_404(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    assert _patch(client, uuid.uuid4(), {"full_name": "X"}).status_code == 404


def test_role_changes_only_between_admin_and_support_staff(
    client: TestClient, world: World
) -> None:
    login(client, "admin@t.example")
    promoted = _patch(client, world.agent_a.id, {"role": "ADMIN"})
    assert promoted.status_code == 200 and promoted.json()["role"] == "ADMIN"

    to_customer = _patch(client, world.agent_a.id, {"role": "CUSTOMER"})
    assert to_customer.status_code == 400
    assert to_customer.json()["detail"] == (
        "Role can only change between Admin and Support staff."
    )
    from_customer = _patch(client, world.customer_a.id, {"role": "AGENT"})
    assert from_customer.status_code == 400


def test_admin_cannot_lock_themself_out(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    deactivate = _patch(client, world.admin.id, {"is_active": False})
    assert deactivate.status_code == 400
    assert deactivate.json()["detail"] == "You cannot deactivate your own account."
    demote = _patch(client, world.admin.id, {"role": "AGENT"})
    assert demote.status_code == 400
    assert demote.json()["detail"] == "You cannot change your own role."


def test_deactivated_user_is_signed_out_and_cannot_sign_in(
    client: TestClient, world: World
) -> None:
    with TestClient(app, base_url="https://testserver") as agent:
        assert login(agent, "agent@t.example").status_code == 200

        login(client, "admin@t.example")
        response = _patch(client, world.agent_a.id, {"is_active": False})
        assert response.status_code == 200 and response.json()["is_active"] is False

        assert agent.get("/api/auth/me").status_code == 401
        assert agent.post("/api/auth/refresh", headers=csrf(agent)).status_code == 401
        assert login(agent, "agent@t.example").status_code == 401

        _patch(client, world.agent_a.id, {"is_active": True})
        assert login(agent, "agent@t.example").status_code == 200
