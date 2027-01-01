"""The priority matrix, and setting a priority by hand."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Ticket
from app.models.enums import TicketPriority
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import history, make_ticket

MATRIX = "/api/settings/priority-matrix"
REQUESTER = "a@company-a.example"
AGENT = "agent@t.example"
ADMIN = "admin@t.example"
DEFAULTS = {
    ("HIGH", "HIGH"): "CRITICAL",
    ("HIGH", "MEDIUM"): "HIGH",
    ("HIGH", "LOW"): "MEDIUM",
    ("MEDIUM", "HIGH"): "HIGH",
    ("MEDIUM", "MEDIUM"): "MEDIUM",
    ("MEDIUM", "LOW"): "LOW",
    ("LOW", "HIGH"): "MEDIUM",
    ("LOW", "MEDIUM"): "LOW",
    ("LOW", "LOW"): "LOW",
}


def _send(client: TestClient, method: str, url: str, body: Any = None):
    return client.request(method, url, headers=csrf(client), json=body)


def _create(client: TestClient, **body: Any) -> dict[str, Any]:
    base = {"title": "Help", "description": "Please", "request_type": "INCIDENT"}
    response = _send(client, "POST", "/api/tickets", base | body)
    assert response.status_code == 201, response.text
    return response.json()


def _patch(client: TestClient, ticket_id: object, **body: Any) -> dict[str, Any]:
    response = _send(client, "PATCH", f"/api/tickets/{ticket_id}", body)
    assert response.status_code == 200, response.text
    return response.json()


def _override(client: TestClient, ticket_id: object, priority: str, reason: str):
    body = {"priority": priority, "reason": reason}
    return _send(client, "PUT", f"/api/tickets/{ticket_id}/priority", body)


def _cells(**changes: str) -> dict[str, Any]:
    """The default matrix, with changes such as MEDIUM_MEDIUM="CRITICAL"."""
    return {
        "cells": [
            {"impact": i, "urgency": u, "priority": changes.get(f"{i}_{u}", p)}
            for (i, u), p in DEFAULTS.items()
        ]
    }


# --- Matrix ---


@pytest.mark.parametrize(("levels", "priority"), DEFAULTS.items())
def test_each_cell_gives_its_priority(
    client: TestClient, world: World, levels: tuple[str, str], priority: str
) -> None:
    login(client, AGENT)
    # A priority sent by the browser is ignored.
    ticket = _create(client, impact=levels[0], urgency=levels[1], priority="CRITICAL")
    assert ticket["priority"] == priority
    assert ticket["triage"]["matrix_priority"] == priority


def test_matrix_must_have_all_nine_cells(client: TestClient, world: World) -> None:
    login(client, ADMIN)
    full = _cells()
    missing = {"cells": full["cells"][:8]}
    twice = {"cells": [*full["cells"][:8], full["cells"][0]]}
    empty = {"cells": [*full["cells"][:8], full["cells"][8] | {"priority": None}]}
    no_cells: dict[str, Any] = {"cells": []}
    for body in (missing, twice, empty, no_cells):
        assert _send(client, "PUT", MATRIX, body).status_code == 422
    assert _send(client, "PUT", MATRIX, full).status_code == 200


def test_only_people_with_the_settings_right_change_the_matrix(
    client: TestClient, world: World
) -> None:
    login(client, AGENT)
    assert len(client.get(MATRIX).json()["cells"]) == 9
    assert _send(client, "PUT", MATRIX, _cells()).status_code == 403


def test_a_new_matrix_is_for_new_tickets_and_later_edits(
    client: TestClient, world: World
) -> None:
    login(client, ADMIN)
    old = _create(client)
    assert old["priority"] == "MEDIUM"
    _send(client, "PUT", MATRIX, _cells(MEDIUM_MEDIUM="CRITICAL", LOW_LOW="HIGH"))
    url = f"/api/tickets/{old['id']}"
    assert client.get(url).json()["priority"] == "MEDIUM"
    # Editing something else, or sending the same levels, changes nothing.
    assert _patch(client, old["id"], title="Other")["priority"] == "MEDIUM"
    same = _patch(client, old["id"], impact="MEDIUM", urgency="MEDIUM")
    assert same["priority"] == "MEDIUM"
    assert _patch(client, old["id"], impact="LOW", urgency="LOW")["priority"] == "HIGH"
    assert _create(client)["priority"] == "CRITICAL"


def test_requester_cannot_judge_the_ticket(client: TestClient, world: World) -> None:
    login(client, REQUESTER)
    ticket = _create(client, impact="HIGH", urgency="HIGH", priority="CRITICAL")
    assert ticket["priority"] == "MEDIUM"
    assert ticket["triage"] is None


def test_an_old_ticket_needs_both_levels(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world, priority=TicketPriority.HIGH)
    login(client, AGENT)
    url = f"/api/tickets/{ticket.id}"
    triage = client.get(url).json()["triage"]
    assert triage["impact"] is None and triage["matrix_priority"] is None
    assert _send(client, "PATCH", url, {"impact": "LOW"}).status_code == 400
    assert _patch(client, ticket.id, title="Still high")["priority"] == "HIGH"
    both = _patch(client, ticket.id, impact="LOW", urgency="LOW")
    assert both["priority"] == "LOW"


# --- Override ---


def test_override_is_kept_when_impact_changes(client: TestClient, world: World) -> None:
    login(client, AGENT)
    ticket_id = _create(client)["id"]
    changed = _override(client, ticket_id, "LOW", "Agreed with the requester")
    assert changed.status_code == 200, changed.text
    assert changed.json()["priority"] == "LOW"
    assert changed.json()["due_at"] is None  # LOW has no target
    last = history(client, ticket_id)[-1]
    assert last["action"] == "ticket.priority_overridden"
    assert last["summary"] == ("Priority set by hand to Low: Agreed with the requester")

    edited = _patch(client, ticket_id, impact="HIGH", urgency="HIGH")
    assert edited["priority"] == "LOW"
    assert edited["triage"] == {
        "impact": "HIGH",
        "urgency": "HIGH",
        "matrix_priority": "CRITICAL",
        "overridden": True,
        "reason": "Agreed with the requester",
    }

    url = f"/api/tickets/{ticket_id}/priority"
    cleared = _send(client, "DELETE", url)
    assert cleared.status_code == 200
    assert cleared.json()["priority"] == "CRITICAL"
    assert cleared.json()["triage"]["overridden"] is False
    assert cleared.json()["due_at"] is not None
    assert history(client, ticket_id)[-1]["action"] == "ticket.priority_from_matrix"
    assert _send(client, "DELETE", url).status_code == 400


def test_override_needs_a_reason(client: TestClient, world: World) -> None:
    login(client, AGENT)
    ticket_id = _create(client)["id"]
    assert _override(client, ticket_id, "LOW", "   ").status_code == 422


def test_who_may_override(client: TestClient, world: World) -> None:
    login(client, REQUESTER)
    assert _override(client, world.ticket_a.id, "LOW", "x").status_code == 403
    url = f"/api/tickets/{world.ticket_a.id}/priority"
    assert _send(client, "DELETE", url).status_code == 403
    login(client, AGENT)  # not on team B, so that ticket does not exist for them
    assert _override(client, world.ticket_b.id, "LOW", "x").status_code == 404
    url = f"/api/tickets/{world.ticket_b.id}/priority"
    assert _send(client, "DELETE", url).status_code == 404


def test_requester_does_not_see_the_reason(client: TestClient, world: World) -> None:
    login(client, AGENT)
    _override(client, world.ticket_a.id, "LOW", "Secret reason")
    login(client, REQUESTER)
    response = client.get(f"/api/tickets/{world.ticket_a.id}")
    assert response.json()["priority"] == "LOW"
    assert "Secret reason" not in response.text


def test_requester_cannot_find_tickets_by_impact(
    client: TestClient, db: Session, world: World
) -> None:
    login(client, REQUESTER)
    for level in ("HIGH", "LOW"):  # ignored, so both answers are the same
        found = client.get("/api/tickets", params={"impact": level}).json()
        assert found["total"] == 1


def test_merged_ticket_keeps_its_priority(
    client: TestClient, db: Session, world: World
) -> None:
    target: Ticket = make_ticket(db, world)
    world.ticket_a.merged_into = target
    db.flush()
    login(client, AGENT)
    assert _override(client, world.ticket_a.id, "LOW", "x").status_code == 400
