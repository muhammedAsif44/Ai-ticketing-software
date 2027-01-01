"""Tickets: create, edit, assign, history, reopen (app/services/tickets.py)."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Department, Location, User
from app.models.enums import TicketPriority, TicketStatus, UserRole
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import history, make_ticket, when


def _create(client: TestClient, **body: Any):
    body.setdefault("title", "Login fails")
    body.setdefault("description", "Steps to reproduce")
    body.setdefault("request_type", "INCIDENT")
    return client.post("/api/tickets", headers=csrf(client), json=body)


def _patch(client: TestClient, ticket_id: object, body: dict[str, Any]):
    return client.patch(f"/api/tickets/{ticket_id}", headers=csrf(client), json=body)


def _assign(
    client: TestClient, ticket_id: object, owner: object, helpers: Sequence[Any] = ()
):
    body = {"owner_id": None if owner is None else str(owner)}
    body["helper_ids"] = [str(h) for h in helpers]  # type: ignore[assignment]
    return client.post(
        f"/api/tickets/{ticket_id}/assign", headers=csrf(client), json=body
    )


def _move(client: TestClient, ticket_id: object, status: str):
    return client.post(
        f"/api/tickets/{ticket_id}/status",
        headers=csrf(client),
        json={"status": status},
    )


def _outsider(db: Session) -> User:
    """Support engineer who is on no team."""
    user = User(email="out@t.example", full_name="Out Sider", role=UserRole.AGENT)
    db.add(user)
    db.flush()
    return user


# --- Create ---


def test_customer_raises_a_ticket(
    client: TestClient, world: World, frozen_clock: datetime
) -> None:
    login(client, "a@company-a.example")
    response = _create(client, priority="CRITICAL", impact="HIGH", urgency="HIGH")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["number"].startswith("IT-2027-")
    assert body["status"] == "NEW"
    assert body["source"] == "PORTAL"
    assert body["priority"] == "MEDIUM"  # requesters cannot choose it
    # MEDIUM is 40 business hours: Tuesday 10:00 to Monday 14:00 in Dubai.
    assert when(body["due_at"]) == datetime(2027, 1, 11, 10, 0, tzinfo=UTC)
    assert body["is_overdue"] is False


def test_requester_cannot_raise_for_someone_else(
    client: TestClient, world: World
) -> None:
    login(client, "a@company-a.example")
    response = _create(client, requester_id=str(world.customer_b.id))
    assert response.status_code == 400


def test_staff_raise_for_a_requester_who_then_sees_it(
    client: TestClient, world: World
) -> None:
    login(client, "agent@t.example")
    created = _create(client, requester_id=str(world.customer_b.id))
    assert created.status_code == 201, created.text
    assert created.json()["created_by"]["id"] == str(world.customer_b.id)
    login(client, "b@company-b.example")
    assert client.get(f"/api/tickets/{created.json()['id']}").status_code == 200


def test_ticket_takes_the_requesters_department_and_location(
    client: TestClient, db: Session, world: World
) -> None:
    finance, office = Department(name="Finance"), Location(name="Head Office")
    db.add_all([finance, office])
    db.flush()
    world.customer_a.department_id = finance.id
    world.customer_a.location_id = office.id
    db.flush()
    login(client, "a@company-a.example")
    body = _create(client).json()
    assert body["department"] == {"id": str(finance.id), "name": "Finance"}
    assert body["location"] == {"id": str(office.id), "name": "Head Office"}


def test_deactivated_department_cannot_be_picked(
    client: TestClient, db: Session, world: World
) -> None:
    old = Department(name="Old", is_active=False)
    db.add(old)
    db.flush()
    login(client, "a@company-a.example")
    assert _create(client, department_id=str(old.id)).status_code == 400


def test_staff_choose_impact_urgency_and_tags(
    client: TestClient, world: World, frozen_clock: datetime
) -> None:
    login(client, "agent@t.example")
    response = _create(
        client,
        impact="HIGH",
        urgency="HIGH",
        tags=["Payment", " login ", "payment"],
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["priority"] == "CRITICAL"
    assert body["source"] == "MANUAL"
    assert body["tags"] == ["login", "payment"]
    # CRITICAL is 8 business hours: Tuesday 10:00 to 18:00 in Dubai.
    assert when(body["due_at"]) == datetime(2027, 1, 5, 14, 0, tzinfo=UTC)


def test_low_priority_has_no_due_date(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    response = _create(client, impact="LOW", urgency="LOW")
    assert response.json()["due_at"] is None


# --- Edit ---


def test_edit_logs_old_and_new_values(
    client: TestClient, db: Session, world: World, frozen_clock: datetime
) -> None:
    ticket = make_ticket(db, world, priority=TicketPriority.HIGH, title="Old title")
    login(client, "agent@t.example")
    response = _patch(
        client, ticket.id, {"impact": "HIGH", "urgency": "HIGH", "title": "New title"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "New title"
    # Due date counted again from when the ticket was created.
    assert when(response.json()["due_at"]) == datetime(2027, 1, 5, 14, 0, tzinfo=UTC)
    last = history(client, ticket.id)[-1]
    assert last["action"] == "ticket.updated"
    changes = last["details"]["changes"]  # type: ignore[index]
    assert changes["priority"] == ["HIGH", "CRITICAL"]
    assert changes["title"] == ["Old title", "New title"]
    assert "Priority: High → Critical" in str(last["summary"])


def test_customers_cannot_edit(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    assert _patch(client, world.ticket_a.id, {"title": "Mine"}).status_code == 403


def test_tags_are_changed_and_logged(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world)
    login(client, "agent@t.example")
    _patch(client, ticket.id, {"tags": ["login", "payment"]})
    response = _patch(client, ticket.id, {"tags": ["payment", "mobile"]})
    assert response.json()["tags"] == ["mobile", "payment"]
    last = history(client, ticket.id)[-1]
    assert last["action"] == "ticket.tags_changed"
    assert last["details"] == {"added": ["mobile"], "removed": ["login"]}
    found = client.get("/api/tags", params={"search": "PAY"}).json()
    assert found == ["payment"]


# --- Assign ---


def test_assigning_a_new_ticket_marks_it_assigned(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world)
    login(client, "admin@t.example")
    response = _assign(client, ticket.id, world.agent_a.id)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ASSIGNED"
    assert response.json()["owner"]["full_name"] == world.agent_a.full_name
    actions = [h["action"] for h in history(client, ticket.id)]
    assert actions[-2:] == ["ticket.assigned", "ticket.status_changed"]


def test_owner_must_be_on_the_team(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world)
    outsider = _outsider(db)
    login(client, "admin@t.example")
    response = _assign(client, ticket.id, outsider.id)
    assert response.status_code == 400
    assert "not on this team" in response.json()["detail"]
    assert _assign(client, ticket.id, world.customer_a.id).status_code == 400


def test_owner_can_change_but_not_be_removed(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=TicketStatus.ASSIGNED, owner=world.agent_a)
    login(client, "admin@t.example")
    assert _assign(client, ticket.id, None).status_code == 400
    response = _assign(client, ticket.id, world.admin.id)
    assert response.status_code == 200
    assert response.json()["owner"]["id"] == str(world.admin.id)


def test_helpers_are_added_and_removed(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, status=TicketStatus.ASSIGNED, owner=world.admin)
    login(client, "admin@t.example")
    response = _assign(client, ticket.id, world.admin.id, [world.agent_a.id])
    assert [h["id"] for h in response.json()["helpers"]] == [str(world.agent_a.id)]
    response = _assign(client, ticket.id, world.admin.id, [])
    assert response.json()["helpers"] == []
    entries = [
        h for h in history(client, ticket.id) if h["action"] == "ticket.assigned"
    ]
    assert entries[0]["details"]["helpers_added"] == [world.agent_a.full_name]  # type: ignore[index]
    assert entries[1]["details"]["helpers_removed"] == [world.agent_a.full_name]  # type: ignore[index]


def test_owner_cannot_also_be_a_helper(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world)
    login(client, "admin@t.example")
    response = _assign(client, ticket.id, world.agent_a.id, [world.agent_a.id])
    assert response.status_code == 400


def test_assignable_people_are_admins_and_the_team(
    client: TestClient, db: Session, world: World
) -> None:
    _outsider(db)
    login(client, "agent@t.example")
    people = client.get(f"/api/tickets/{world.ticket_a.id}/assignable").json()
    assert [p["full_name"] for p in people] == ["Admin", "Agent"]


# --- Whole journey and history ---


def test_journey_from_new_to_closed(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    created = _create(
        client,
    ).json()
    ticket_id = created["id"]
    assert _assign(client, ticket_id, world.agent_a.id).status_code == 200
    for status in ("IN_PROGRESS", "RESOLVED", "CLOSED"):
        assert _move(client, ticket_id, status).status_code == 200
    detail = client.get(f"/api/tickets/{ticket_id}").json()
    assert detail["status"] == "CLOSED"
    assert detail["resolved_at"] is not None and detail["closed_at"] is not None
    entries = history(client, ticket_id)
    assert [e["action"] for e in entries] == [
        "ticket.created",
        "ticket.assigned",
        "ticket.status_changed",
        "ticket.status_changed",
        "ticket.status_changed",
        "ticket.status_changed",
    ]
    moves: list[tuple[Any, Any]] = [
        (e["details"]["from"], e["details"]["to"])  # type: ignore[index]
        for e in entries
        if e["action"] == "ticket.status_changed"
    ]
    assert moves == [
        ("NEW", "ASSIGNED"),
        ("ASSIGNED", "IN_PROGRESS"),
        ("IN_PROGRESS", "RESOLVED"),
        ("RESOLVED", "CLOSED"),
    ]
    assert entries[0]["actor"]["full_name"] == "Admin"  # type: ignore[index]


def test_reopen_counts_and_restarts_the_due_date(
    client: TestClient, db: Session, world: World, frozen_clock: datetime
) -> None:
    ticket = make_ticket(db, world, status=TicketStatus.RESOLVED, owner=world.agent_a)
    ticket.resolved_at = frozen_clock - timedelta(days=1)
    db.flush()
    login(client, "agent@t.example")
    body = _move(client, ticket.id, "IN_PROGRESS").json()
    assert body["reopen_count"] == 1
    assert body["resolved_at"] is None
    # HIGH is 16 business hours from now: Tuesday 10:00 to Wednesday 17:00.
    assert when(body["due_at"]) == datetime(2027, 1, 6, 13, 0, tzinfo=UTC)
    assert (
        history(client, ticket.id)[-1]["summary"] == "Reopened: Resolved → In progress"
    )


def test_overdue_only_while_open(client: TestClient, db: Session, world: World) -> None:
    ticket = make_ticket(
        db, world, status=TicketStatus.IN_PROGRESS, owner=world.agent_a
    )
    ticket.due_at = datetime.now(UTC) - timedelta(hours=1)
    db.flush()
    login(client, "agent@t.example")
    assert client.get(f"/api/tickets/{ticket.id}").json()["is_overdue"] is True
    _move(client, ticket.id, "RESOLVED")
    assert client.get(f"/api/tickets/{ticket.id}").json()["is_overdue"] is False


def test_customers_cannot_see_history(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    response = client.get(f"/api/tickets/{world.ticket_a.id}/history")
    assert response.status_code == 403


def test_move_to_another_team(client: TestClient, db: Session, world: World) -> None:
    ticket = make_ticket(db, world, status=TicketStatus.ASSIGNED, owner=world.agent_a)
    login(client, "admin@t.example")
    url = f"/api/tickets/{ticket.id}/assign"
    body = {"team_id": str(world.team_b.id), "owner_id": str(world.agent_a.id)}
    refused = client.post(url, headers=csrf(client), json=body)
    assert refused.status_code == 400  # the owner is not on the new team

    moved = client.post(url, headers=csrf(client), json={**body, "owner_id": None})
    assert moved.status_code == 200, moved.text
    assert moved.json()["team"]["name"] == "Team B"
    assert moved.json()["owner"] is None
    summary = [h["summary"] for h in history(client, ticket.id)][-1]
    assert summary == "Team: Team A → Team B; Owner: Agent → nobody"
    login(client, "agent@t.example")  # no longer theirs
    assert client.get(f"/api/tickets/{ticket.id}").status_code == 404
