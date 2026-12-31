"""Custom staff roles: the roles API, and how a role changes what people may do."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import StaffRole, User
from app.models.enums import TicketScope
from tests.auth_helpers import World, csrf, login


def _role(
    db: Session,
    name: str,
    perms: dict[str, Any],
    scope: TicketScope = TicketScope.TEAM,
) -> StaffRole:
    role = StaffRole(name=name, permissions=perms, ticket_scope=scope)
    db.add(role)
    db.flush()
    return role


def _give(db: Session, user: User, role: StaffRole) -> None:
    user.staff_role = role
    db.flush()


def _new_role(client: TestClient, **body: Any):
    body.setdefault("permissions", {"tickets": ["read"]})
    return client.post("/api/roles", headers=csrf(client), json=body)


# --- A role changes what someone may do ---


def test_role_without_organisation_rights_cannot_list_teams(
    client: TestClient, db: Session, world: World
) -> None:
    _give(db, world.agent_a, _role(db, "Tickets only", {"tickets": ["update"]}))
    login(client, "agent@t.example")
    assert client.get("/api/teams").status_code == 403
    assert client.get("/api/tickets").status_code == 200


def test_role_with_user_rights_can_list_users(
    client: TestClient, db: Session, world: World
) -> None:
    _give(db, world.agent_a, _role(db, "People", {"users": ["read"]}))
    login(client, "agent@t.example")
    assert client.get("/api/users").status_code == 200


def test_all_scope_sees_other_teams_tickets(
    client: TestClient, db: Session, world: World
) -> None:
    role = _role(db, "Supervisor", {"tickets": ["read"]}, TicketScope.ALL)
    _give(db, world.agent_a, role)
    login(client, "agent@t.example")
    assert client.get(f"/api/tickets/{world.ticket_b.id}").status_code == 200


def test_team_scope_still_hides_other_teams_tickets(
    client: TestClient, db: Session, world: World
) -> None:
    _give(db, world.agent_a, _role(db, "Helper", {"tickets": ["read"]}))
    login(client, "agent@t.example")
    assert client.get(f"/api/tickets/{world.ticket_b.id}").status_code == 404


def test_me_lists_rights_and_role_name(
    client: TestClient, db: Session, world: World
) -> None:
    login(client, "agent@t.example")
    me = client.get("/api/auth/me").json()
    assert me["role_label"] == "Support engineer"
    assert me["permissions"]["organisation"] == ["read"]
    _give(db, world.agent_a, _role(db, "Team lead", {"users": ["read"]}))
    me = client.get("/api/auth/me").json()
    assert me["role_label"] == "Team lead"
    assert me["permissions"] == {"users": ["read"]}


def test_database_refuses_a_custom_role_for_non_agents(
    db: Session, world: World
) -> None:
    world.customer_a.staff_role = _role(db, "Odd", {"tickets": ["read"]})
    with pytest.raises(IntegrityError):
        db.flush()


# --- Roles API ---


def test_admin_creates_a_role(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = _new_role(
        client,
        name="  Team lead ",
        description="Leads a team",
        ticket_scope="ALL",
        permissions={"tickets": ["update"], "users": ["read"]},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Team lead"
    assert body["kind"] == "custom"
    assert body["ticket_scope"] == "ALL"
    assert body["permissions"] == {"tickets": ["read", "update"], "users": ["read"]}
    assert body["people"] == 0


def test_list_shows_built_in_roles_then_custom_ones(
    client: TestClient, db: Session, world: World
) -> None:
    _give(db, world.agent_a, _role(db, "Team lead", {"tickets": ["read"]}))
    login(client, "admin@t.example")
    body = client.get("/api/roles").json()
    assert [(r["name"], r["kind"], r["people"]) for r in body["roles"]] == [
        ("Admin", "admin", 1),
        ("Support engineer", "support", 1),  # the disabled agent counts too
        ("Requester", "customer", 2),
        ("Team lead", "custom", 1),
    ]
    tickets = body["modules"][0]
    assert tickets["key"] == "tickets"
    assert [a["action"] for a in tickets["actions"]] == [
        "read",
        "create",
        "update",
        "delete",
    ]


def test_role_names_are_unique_ignoring_case(
    client: TestClient, db: Session, world: World
) -> None:
    _role(db, "Team lead", {"tickets": ["read"]})
    login(client, "admin@t.example")
    assert _new_role(client, name="TEAM LEAD").status_code == 409


def test_built_in_role_names_are_reserved(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    assert _new_role(client, name="support engineer").status_code == 409


def test_unused_actions_are_refused(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = _new_role(client, name="Bad", permissions={"organisation": ["delete"]})
    assert response.status_code == 400


def test_role_needs_at_least_one_right(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    assert _new_role(client, name="Empty", permissions={}).status_code == 400


def test_admin_edits_a_role(client: TestClient, db: Session, world: World) -> None:
    role = _role(db, "Helper", {"tickets": ["read"]})
    login(client, "admin@t.example")
    response = client.patch(
        f"/api/roles/{role.id}",
        headers=csrf(client),
        json={"permissions": {"tickets": ["read", "update"]}, "ticket_scope": "ALL"},
    )
    assert response.status_code == 200
    assert response.json()["permissions"] == {"tickets": ["read", "update"]}
    assert response.json()["ticket_scope"] == "ALL"
    assert response.json()["name"] == "Helper"


def test_cannot_delete_a_role_people_have(
    client: TestClient, db: Session, world: World
) -> None:
    role = _role(db, "Helper", {"tickets": ["read"]})
    _give(db, world.agent_a, role)
    login(client, "admin@t.example")
    response = client.delete(f"/api/roles/{role.id}", headers=csrf(client))
    assert response.status_code == 409
    assert "1 person has this role" in response.json()["detail"]


def test_delete_an_unused_role(client: TestClient, db: Session, world: World) -> None:
    role = _role(db, "Helper", {"tickets": ["read"]})
    login(client, "admin@t.example")
    assert client.delete(f"/api/roles/{role.id}", headers=csrf(client)).status_code == (
        204
    )
    assert db.get(StaffRole, role.id) is None


def test_cannot_give_rights_you_do_not_have(
    client: TestClient, db: Session, world: World
) -> None:
    _give(db, world.agent_a, _role(db, "Role maker", {"roles": ["create"]}))
    login(client, "agent@t.example")
    response = _new_role(client, name="Bigger", permissions={"users": ["update"]})
    assert response.status_code == 400
    assert "Users" in response.json()["detail"]
    assert _new_role(
        client, name="Same", permissions={"roles": ["read"]}
    ).status_code == (201)


def test_cannot_edit_your_own_role(
    client: TestClient, db: Session, world: World
) -> None:
    role = _role(db, "Role editor", {"roles": ["update"]})
    _give(db, world.agent_a, role)
    login(client, "agent@t.example")
    response = client.patch(
        f"/api/roles/{role.id}", headers=csrf(client), json={"description": "x"}
    )
    assert response.status_code == 400


def test_customers_and_support_staff_cannot_see_roles(
    client: TestClient, world: World
) -> None:
    login(client, "agent@t.example")
    assert client.get("/api/roles").status_code == 403
    login(client, "a@company-a.example")
    assert client.get("/api/roles").status_code == 403


# --- Giving people roles ---


def test_admin_gives_an_agent_a_custom_role(
    client: TestClient, db: Session, world: World
) -> None:
    role = _role(db, "Team lead", {"tickets": ["read"]})
    login(client, "admin@t.example")
    response = client.patch(
        f"/api/users/{world.agent_a.id}",
        headers=csrf(client),
        json={"role": "AGENT", "staff_role_id": str(role.id)},
    )
    assert response.status_code == 200
    assert response.json()["role_label"] == "Team lead"
    assert response.json()["staff_role_id"] == str(role.id)


def test_making_someone_admin_drops_their_custom_role(
    client: TestClient, db: Session, world: World
) -> None:
    _give(db, world.agent_a, _role(db, "Team lead", {"tickets": ["read"]}))
    login(client, "admin@t.example")
    response = client.patch(
        f"/api/users/{world.agent_a.id}", headers=csrf(client), json={"role": "ADMIN"}
    )
    assert response.status_code == 200
    assert response.json()["role_label"] == "Admin"
    assert response.json()["staff_role_id"] is None


def test_only_admins_make_admins(client: TestClient, db: Session, world: World) -> None:
    people = _role(db, "People", {"users": ["update"]}, TicketScope.ALL)
    _give(db, world.agent_a, people)
    other = User(email="other@t.example", full_name="Other", role="AGENT")
    db.add(other)
    db.flush()
    login(client, "agent@t.example")
    response = client.patch(
        f"/api/users/{other.id}", headers=csrf(client), json={"role": "ADMIN"}
    )
    assert response.status_code == 400
    assert "Only an admin" in response.json()["detail"]
    response = client.patch(
        f"/api/users/{world.admin.id}", headers=csrf(client), json={"full_name": "X"}
    )
    assert response.status_code == 400
    assert "Only an admin" in response.json()["detail"]


def test_invite_with_a_custom_role(
    client: TestClient, db: Session, world: World, outbox: list[Any]
) -> None:
    role = _role(db, "Team lead", {"tickets": ["read"]})
    login(client, "admin@t.example")
    response = client.post(
        "/api/users/invite",
        headers=csrf(client),
        json={
            "email": "new@t.example",
            "full_name": "New Person",
            "role": "AGENT",
            "staff_role_id": str(role.id),
        },
    )
    assert response.status_code == 201
    assert response.json()["role_label"] == "Team lead"


def test_custom_roles_are_only_for_staff_accounts(
    client: TestClient, db: Session, world: World
) -> None:
    role = _role(db, "Team lead", {"tickets": ["read"]})
    login(client, "admin@t.example")
    response = client.post(
        "/api/users/invite",
        headers=csrf(client),
        json={
            "email": "new@t.example",
            "full_name": "New Person",
            "role": "ADMIN",
            "staff_role_id": str(role.id),
        },
    )
    assert response.status_code == 422


def test_role_options_for_the_user_form(
    client: TestClient, db: Session, world: World
) -> None:
    role = _role(db, "Team lead", {"tickets": ["read"]})
    login(client, "admin@t.example")
    options = client.get("/api/users/role-options").json()
    assert [(o["name"], o["role"], o["staff_role_id"]) for o in options] == [
        ("Admin", "ADMIN", None),
        ("Support engineer", "AGENT", None),
        ("Requester", "CUSTOMER", None),
        ("Team lead", "AGENT", str(role.id)),
    ]
