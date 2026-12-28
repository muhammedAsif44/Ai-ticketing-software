"""Projects and their teams (which staff work on which project)."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Customer
from tests.auth_helpers import World, csrf, login


def _company_b_id(db: Session) -> uuid.UUID:
    company = db.scalar(select(Customer).where(Customer.name == "Company B"))
    assert company is not None
    return company.id


def _new_project(client: TestClient, customer_id: uuid.UUID, name: str):
    return client.post(
        "/api/projects",
        headers=csrf(client),
        json={"customer_id": str(customer_id), "name": name},
    )


def _add_member(client: TestClient, project_id: uuid.UUID, user_id: uuid.UUID):
    return client.post(
        f"/api/projects/{project_id}/members",
        headers=csrf(client),
        json={"user_id": str(user_id)},
    )


# --- Create and edit ---


def test_admin_creates_project(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.post(
        "/api/projects",
        headers=csrf(client),
        json={
            "customer_id": str(world.customer_a_company.id),
            "name": " Mobile App ",
            "description": "iOS and Android",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Mobile App"
    assert body["customer_name"] == "Company A"
    assert body["description"] == "iOS and Android"
    assert body["members"] == [] and body["member_count"] == 0


def test_same_project_name_for_same_customer_is_409(
    client: TestClient, world: World
) -> None:
    login(client, "admin@t.example")
    response = _new_project(client, world.customer_a_company.id, "a app")
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "This customer already has a project with this name."
    )


def test_same_project_name_for_another_customer_is_fine(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "admin@t.example")
    assert _new_project(client, _company_b_id(db), "A App").status_code == 201


def test_project_for_inactive_customer_is_400(client: TestClient, world: World) -> None:
    world.customer_a_company.is_active = False
    login(client, "admin@t.example")
    response = _new_project(client, world.customer_a_company.id, "New")
    assert response.status_code == 400
    assert "deactivated" in response.json()["detail"]


def test_project_for_unknown_customer_is_404(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    assert _new_project(client, uuid.uuid4(), "New").status_code == 404


def test_project_input_is_validated(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.post(
        "/api/projects",
        headers=csrf(client),
        json={
            "customer_id": str(world.customer_a_company.id),
            "name": "",
            "description": "x" * 2001,
        },
    )
    assert response.status_code == 422
    assert [d["msg"] for d in response.json()["detail"]] == [
        "Name cannot be empty.",
        "Description must be at most 2000 characters.",
    ]


def test_deactivate_project_and_status_filter(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    patch = client.patch(
        f"/api/projects/{world.ticket_a.project_id}",
        headers=csrf(client),
        json={"is_active": False, "description": "Paused"},
    )
    assert patch.status_code == 200
    assert patch.json()["is_active"] is False
    assert patch.json()["description"] == "Paused"
    names = [p["name"] for p in client.get("/api/projects").json()["items"]]
    assert names == ["B App"]
    every = client.get("/api/projects", params={"status": "all"}).json()
    assert every["total"] == 2


def test_filter_by_customer_and_search(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    by_customer = client.get(
        "/api/projects", params={"customer_id": str(world.customer_a_company.id)}
    )
    assert [p["name"] for p in by_customer.json()["items"]] == ["A App"]
    by_customer_name = client.get("/api/projects", params={"search": "company b"})
    assert [p["name"] for p in by_customer_name.json()["items"]] == ["B App"]


# --- Who may see ---


def test_agent_sees_only_own_projects(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    items = client.get("/api/projects").json()["items"]
    assert [p["name"] for p in items] == ["A App"]
    assert client.get(f"/api/projects/{world.ticket_b.project_id}").status_code == 404


def test_agent_cannot_create_project(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    response = _new_project(client, world.customer_a_company.id, "X")
    assert response.status_code == 403


def test_customer_user_cannot_list_projects(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    assert client.get("/api/projects").status_code == 403


# --- Team ---


def test_added_agent_sees_the_project_and_its_tickets(
    client: TestClient, world: World
) -> None:
    login(client, "admin@t.example")
    response = _add_member(client, world.ticket_b.project_id, world.agent_a.id)
    assert response.status_code == 200
    assert [m["email"] for m in response.json()["members"]] == ["agent@t.example"]

    login(client, "agent@t.example")
    tickets = {t["title"] for t in client.get("/api/tickets").json()["items"]}
    assert "B secret problem" in tickets
    customers = [c["name"] for c in client.get("/api/customers").json()["items"]]
    assert customers == ["Company A", "Company B"]


def test_only_active_staff_can_join_a_team(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    project = world.ticket_b.project_id
    customer = _add_member(client, project, world.customer_a.id)
    assert customer.status_code == 400
    assert customer.json()["detail"] == (
        "Only Admins and Support staff can join a project team."
    )
    disabled = _add_member(client, project, world.disabled.id)
    assert disabled.status_code == 400
    assert _add_member(client, project, uuid.uuid4()).status_code == 404


def test_adding_a_member_twice_is_409(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = _add_member(client, world.ticket_a.project_id, world.agent_a.id)
    assert response.status_code == 409
    assert response.json()["detail"] == "This person is already on the team."


def test_removed_agent_loses_access(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    project = world.ticket_a.project_id
    url = f"/api/projects/{project}/members/{world.agent_a.id}"
    assert client.delete(url, headers=csrf(client)).status_code == 204
    assert client.delete(url, headers=csrf(client)).status_code == 404

    login(client, "agent@t.example")
    assert client.get(f"/api/projects/{project}").status_code == 404
    assert client.get("/api/tickets").json()["items"] == []


def test_agent_cannot_change_a_team(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    response = _add_member(client, world.ticket_a.project_id, world.admin.id)
    assert response.status_code == 403
