"""Ticket list: filters, views, search, sort, paging and dashboard counts."""

import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, insert
from sqlalchemy.orm import Session

from app.models import Tag, Ticket
from app.models.enums import RequestType, TicketPriority, TicketSource, TicketStatus
from app.models.ticket import OLD_TYPE
from tests.auth_helpers import World, login
from tests.ticket_helpers import make_ticket

URL = "/api/tickets"


def _titles(client: TestClient, **params: Any) -> list[str]:
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return [t["title"] for t in response.json()["items"]]


@pytest.fixture
def three(db: Session, world: World) -> dict[str, Ticket]:
    S = TicketStatus
    crash = make_ticket(
        db,
        world,
        status=S.IN_PROGRESS,
        owner=world.agent_a,
        title="App crashes on start",
    )
    crash.description = "The Android app crashed twice after the update."
    crash.priority = TicketPriority.CRITICAL
    crash.tags = [Tag(name="android")]
    slow = make_ticket(db, world, status=S.NEW, owner=None, title="Report is slow")
    slow.priority = TicketPriority.LOW
    slow.request_type = RequestType.SERVICE_REQUEST
    slow.due_at = datetime.now(UTC) - timedelta(hours=2)
    done = make_ticket(
        db, world, status=S.RESOLVED, owner=world.admin, title="Old login issue"
    )
    done.resolved_at = datetime.now(UTC)
    db.flush()
    return {"crash": crash, "slow": slow, "done": done}


def test_filters(client: TestClient, world: World, three: dict[str, Ticket]) -> None:
    login(client, "admin@t.example")
    world_titles = {world.ticket_a.title, world.ticket_b.title}  # both NEW
    assert set(_titles(client, status="NEW")) == {"Report is slow", *world_titles}
    both = set(_titles(client, status=["NEW", "RESOLVED"]))
    assert both == {"Report is slow", "Old login issue", *world_titles}
    assert _titles(client, priority="CRITICAL") == ["App crashes on start"]
    assert _titles(client, request_type="SERVICE_REQUEST") == ["Report is slow"]
    assert _titles(client, tag="ANDROID") == ["App crashes on start"]
    assert _titles(client, owner_id=str(world.admin.id)) == ["Old login issue"]
    team_b = str(world.team_b.id)
    assert _titles(client, team_id=team_b) == [world.ticket_b.title]


def test_views(
    client: TestClient, db: Session, world: World, three: dict[str, Ticket]
) -> None:
    three["done"].assignees.append(world.agent_a)
    db.flush()
    login(client, "agent@t.example")
    # Mine: open tickets I own or help on. The resolved one is not open.
    assert _titles(client, view="mine") == ["App crashes on start"]
    assert set(_titles(client, view="unassigned")) == {
        "Report is slow",
        world.ticket_a.title,
    }
    assert _titles(client, view="overdue") == ["Report is slow"]
    assert "Old login issue" not in _titles(client, view="open")
    assert "Old login issue" in _titles(client)


def test_staff_list_for_owner_filter(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    names = [s["full_name"] for s in client.get(f"{URL}/staff").json()]
    assert names == ["Admin", "Agent"]
    login(client, "a@company-a.example")
    assert client.get(f"{URL}/staff").status_code == 403


def test_search_by_number_words_and_part_of_title(
    client: TestClient, world: World, three: dict[str, Ticket]
) -> None:
    login(client, "admin@t.example")
    number = three["slow"].number
    assert _titles(client, search=f"TKT-{number}") == ["Report is slow"]
    assert _titles(client, search=str(number)) == ["Report is slow"]
    # Whole words, with English word forms: "crash" finds "crashed".
    assert _titles(client, search="android crash") == ["App crashes on start"]
    assert _titles(client, search="logi") == ["Old login issue"]


def test_requesters_search_only_their_own(
    client: TestClient, world: World, three: dict[str, Ticket]
) -> None:
    login(client, "b@company-b.example")
    assert _titles(client, search="crash") == []
    assert _titles(client) == [world.ticket_b.title]


def test_sort_and_paging(
    client: TestClient, world: World, three: dict[str, Ticket]
) -> None:
    login(client, "admin@t.example")
    by_priority = _titles(client, sort="priority", team_id=str(world.team_a.id))
    assert by_priority[0] == "App crashes on start"
    assert by_priority[-1] == "Report is slow"
    page = client.get(URL, params={"page_size": 2, "page": 2, "sort": "-number"}).json()
    assert page["total"] == 5
    assert len(page["items"]) == 2
    assert page["page"] == 2


def test_list_rows_carry_names_and_overdue(
    client: TestClient, world: World, three: dict[str, Ticket]
) -> None:
    login(client, "admin@t.example")
    rows = {t["title"]: t for t in client.get(URL).json()["items"]}
    assert rows["Report is slow"]["is_overdue"] is True
    assert rows["App crashes on start"]["owner"]["full_name"] == "Agent"
    assert rows["App crashes on start"]["team_name"] == "Team A"
    assert rows["App crashes on start"]["requester_name"] == "A"


def test_dashboard_counts_follow_permissions(
    client: TestClient, world: World, three: dict[str, Ticket]
) -> None:
    login(client, "admin@t.example")
    assert client.get("/api/dashboard").json() == {
        "open": 4,
        "unassigned": 3,
        "overdue": 1,
        "resolved_this_week": 1,
        "mine": 0,
    }
    login(client, "b@company-b.example")
    counts = client.get("/api/dashboard").json()
    assert counts["open"] == 1
    assert counts["overdue"] == 0


@pytest.fixture
def statements(db: Session) -> Iterator[list[str]]:
    seen: list[str] = []

    def count(*args: Any) -> None:
        seen.append(str(args[2]))

    engine = db.get_bind().engine
    event.listen(engine, "before_cursor_execute", count)
    yield seen
    event.remove(engine, "before_cursor_execute", count)


def test_no_n_plus_one(
    client: TestClient, db: Session, world: World, statements: list[str]
) -> None:
    for i in range(30):
        make_ticket(
            db, world, status=TicketStatus.ASSIGNED, owner=world.agent_a, title=f"T{i}"
        )
    login(client, "admin@t.example")
    statements.clear()
    client.get(URL, params={"page_size": 5})
    few = len(statements)
    statements.clear()
    client.get(URL, params={"page_size": 30})
    assert len(statements) == few


def test_lists_stay_quick_with_10000_tickets(
    client: TestClient, db: Session, world: World
) -> None:
    team = world.team_a.id
    now = datetime.now(UTC)
    rows = [
        {
            "title": f"Sample {i} {'payment' if i % 7 == 0 else 'login'} problem",
            "description": "Sample ticket text for the speed test.",
            "type": OLD_TYPE[RequestType.INCIDENT],
            "request_type": RequestType.INCIDENT,
            "priority": list(TicketPriority)[i % 4],
            "status": list(TicketStatus)[i % 6],
            "source": TicketSource.PORTAL,
            "team_id": team,
            "created_by_id": world.customer_a.id,
            "created_at": now - timedelta(minutes=i),
            "updated_at": now - timedelta(minutes=i),
            "due_at": now + timedelta(hours=(i % 50) - 25),
        }
        for i in range(10_000)
    ]
    for start in range(0, len(rows), 2000):
        db.execute(insert(Ticket), rows[start : start + 2000])
    db.flush()
    login(client, "agent@t.example")
    checks = [
        {},
        {"search": "payment", "sort": "priority"},
        {"view": "overdue", "sort": "due"},
        {"status": ["NEW", "ASSIGNED"], "page": 40},
    ]
    for params in checks:
        started = time.perf_counter()
        response = client.get(URL, params=params)
        elapsed = time.perf_counter() - started
        assert response.status_code == 200
        assert elapsed < 1.0, (params, elapsed)
    started = time.perf_counter()
    assert client.get("/api/dashboard").json()["open"] > 0
    assert time.perf_counter() - started < 1.0
    assert client.get(URL).json()["total"] == 10_001
