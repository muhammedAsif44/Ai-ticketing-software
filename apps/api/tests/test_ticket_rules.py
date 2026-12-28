"""Editable ticket rules: business hours and the target time per priority."""

from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient

from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import when

RULES = "/api/settings/ticket-rules"


def _rules(**changes: Any) -> dict[str, Any]:
    rules: dict[str, Any] = {
        "timezone": "Asia/Kolkata",
        "work_days": [1, 2, 3, 4, 5],
        "day_start": "09:00",
        "day_end": "18:00",
        "targets": [
            {"priority": "CRITICAL", "target_hours": 8},
            {"priority": "HIGH", "target_hours": 16},
            {"priority": "MEDIUM", "target_hours": 40},
            {"priority": "LOW", "target_hours": None},
        ],
    }
    rules.update(changes)
    return rules


def test_staff_can_read_the_defaults(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    body = client.get(RULES).json()
    assert body["timezone"] == "Asia/Kolkata"
    assert body["work_days"] == [1, 2, 3, 4, 5]
    assert body["day_start"] == "09:00:00"
    assert body["day_end"] == "18:00:00"
    assert {t["priority"]: t["target_hours"] for t in body["targets"]} == {
        "CRITICAL": 8,
        "HIGH": 16,
        "MEDIUM": 40,
        "LOW": None,
    }


def test_support_staff_cannot_change_rules(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    assert client.put(RULES, headers=csrf(client), json=_rules()).status_code == 403


def test_unknown_time_zone_is_refused(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.put(
        RULES, headers=csrf(client), json=_rules(timezone="Mars/Base")
    )
    assert response.status_code == 422


def test_day_must_end_after_it_starts(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    body = _rules(day_start="18:00", day_end="09:00")
    assert client.put(RULES, headers=csrf(client), json=body).status_code == 422


def test_every_priority_needs_one_target(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    body = _rules(targets=[{"priority": "CRITICAL", "target_hours": 8}])
    assert client.put(RULES, headers=csrf(client), json=body).status_code == 422


def test_new_rules_change_new_due_dates(
    client: TestClient, world: World, frozen_clock: datetime
) -> None:
    login(client, "admin@t.example")
    body = _rules(
        timezone="UTC",
        day_start="08:00",
        day_end="12:00",
        targets=[
            {"priority": "CRITICAL", "target_hours": 2},
            {"priority": "HIGH", "target_hours": 16},
            {"priority": "MEDIUM", "target_hours": 40},
            {"priority": "LOW", "target_hours": None},
        ],
    )
    saved = client.put(RULES, headers=csrf(client), json=body)
    assert saved.status_code == 200, saved.text
    ticket = client.post(
        "/api/tickets",
        headers=csrf(client),
        json={
            "project_id": str(world.ticket_a.project_id),
            "title": "Down",
            "description": "All down",
            "type": "BUG",
            "priority": "CRITICAL",
        },
    ).json()
    # Now is Tuesday 04:30 UTC; work starts 08:00, so 2 hours ends at 10:00.
    assert when(ticket["due_at"]) == datetime(2027, 1, 5, 10, 0, tzinfo=UTC)
