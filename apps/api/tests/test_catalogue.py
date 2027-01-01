"""Categories, subcategories, services, issue types, and choosing them."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category, IssueType, Service, Subcategory
from tests.auth_helpers import World, csrf, login
from tests.ticket_helpers import history, make_ticket

REQUESTER = "a@company-a.example"
AGENT = "agent@t.example"
LISTS = ["/api/categories", "/api/services", "/api/issue-types"]


def _send(client: TestClient, method: str, url: str, body: Any = None):
    return client.request(method, url, headers=csrf(client), json=body)


def _names(name: str, order: int = 0) -> dict[str, Any]:
    return {"name": name, "name_ar": f"{name} ar", "sort_order": order}


@pytest.fixture
def admin(client: TestClient, world: World) -> TestClient:
    login(client, "admin@t.example")
    return client


@pytest.fixture
def lists(db: Session) -> dict[str, Any]:
    """Two categories with one subcategory each, a service and an issue type."""
    hardware = Category(name="Hardware", name_ar="الأجهزة")
    network = Category(name="Network", name_ar="الشبكة")
    laptop = Subcategory(name="Laptop", name_ar="حاسوب", category=hardware)
    wifi = Subcategory(name="Wi-Fi", name_ar="واي فاي", category=network)
    email = Service(name="Email", name_ar="البريد")
    slow = IssueType(name="Slow", name_ar="بطيء")
    db.add_all([hardware, network, laptop, wifi, email, slow])
    db.flush()
    return {
        "hardware": hardware,
        "network": network,
        "laptop": laptop,
        "wifi": wifi,
        "email": email,
        "slow": slow,
    }


def _create(client: TestClient, **body: Any):
    base = {"title": "Help", "description": "Please", "request_type": "INCIDENT"}
    return _send(client, "POST", "/api/tickets", base | body)


def _patch(client: TestClient, ticket_id: object, **body: Any):
    return _send(client, "PATCH", f"/api/tickets/{ticket_id}", body)


# --- Settings pages ---


@pytest.mark.parametrize("url", LISTS)
def test_add_edit_order_and_deactivate(admin: TestClient, url: str) -> None:
    second = _send(admin, "POST", url, _names("Second", 2))
    assert second.status_code == 201, second.text
    first = _send(admin, "POST", url, _names("first", 1)).json()
    assert [e["name"] for e in admin.get(url).json()["items"]] == ["first", "Second"]
    assert _send(admin, "POST", url, _names("SECOND")).status_code == 409

    item = f"{url}/{first['id']}"
    changed = _send(admin, "PATCH", item, {"name_ar": "أول", "is_active": False})
    assert changed.status_code == 200
    assert changed.json()["name"] == "first"
    assert changed.json()["name_ar"] == "أول"
    assert [e["name"] for e in admin.get(url).json()["items"]] == ["Second"]
    found = admin.get(url, params={"status": "all", "search": "أول"}).json()
    assert [e["name"] for e in found["items"]] == ["first"]


@pytest.mark.parametrize("url", LISTS)
def test_both_names_are_required(admin: TestClient, url: str) -> None:
    assert _send(admin, "POST", url, {"name": "Only English"}).status_code == 422
    body = {"name": "English", "name_ar": "  "}
    assert _send(admin, "POST", url, body).status_code == 422


def test_subcategory_names_are_unique_per_category(
    admin: TestClient, lists: dict[str, Any]
) -> None:
    hardware = f"/api/categories/{lists['hardware'].id}/subcategories"
    network = f"/api/categories/{lists['network'].id}/subcategories"
    assert _send(admin, "POST", hardware, _names("Other")).status_code == 201
    assert _send(admin, "POST", network, _names("Other")).status_code == 201
    assert _send(admin, "POST", hardware, _names("other")).status_code == 409
    items = admin.get(hardware).json()["items"]
    assert [e["name"] for e in items] == ["Laptop", "Other"]


def test_only_unused_entries_can_be_deleted(
    admin: TestClient, lists: dict[str, Any]
) -> None:
    ticket = _create(
        admin,
        category_id=str(lists["hardware"].id),
        subcategory_id=str(lists["laptop"].id),
        service_id=str(lists["email"].id),
        issue_type_id=str(lists["slow"].id),
    )
    assert ticket.status_code == 201, ticket.text
    used = {
        "categories": "hardware",
        "subcategories": "laptop",
        "services": "email",
        "issue-types": "slow",
    }
    for path, key in used.items():
        url = f"/api/{path}/{lists[key].id}"
        assert admin.get(url).json()["tickets"] == 1
        refused = _send(admin, "DELETE", url)
        assert refused.status_code == 409
        assert "Deactivate it instead" in refused.json()["detail"]
    # A category that still has subcategories is in use too.
    network = f"/api/categories/{lists['network'].id}"
    assert _send(admin, "DELETE", network).status_code == 409
    wifi = f"/api/subcategories/{lists['wifi'].id}"
    assert _send(admin, "DELETE", wifi).status_code == 204
    assert _send(admin, "DELETE", network).status_code == 204
    assert admin.get(network).status_code == 404


@pytest.mark.parametrize(
    "url", [*LISTS, "/api/tags/usage", "/api/settings/priority-matrix"]
)
def test_requester_cannot_open_the_settings_api(
    client: TestClient, world: World, url: str
) -> None:
    login(client, REQUESTER)
    assert client.get(url).status_code == 403


def test_every_change_needs_its_right(
    client: TestClient, world: World, lists: dict[str, Any]
) -> None:
    category = f"/api/categories/{lists['hardware'].id}"
    subcategory = f"/api/subcategories/{lists['laptop'].id}"
    calls = [
        *[("POST", url, _names("New")) for url in LISTS],
        ("POST", f"{category}/subcategories", _names("New")),
        ("PATCH", category, {"name": "New"}),
        ("PATCH", subcategory, {"name": "New"}),
        ("PATCH", f"/api/services/{lists['email'].id}", {"name": "New"}),
        ("PATCH", f"/api/issue-types/{lists['slow'].id}", {"name": "New"}),
        ("DELETE", category, None),
        ("DELETE", subcategory, None),
        ("DELETE", f"/api/services/{lists['email'].id}", None),
        ("DELETE", f"/api/issue-types/{lists['slow'].id}", None),
    ]
    for email in (REQUESTER, AGENT):  # a support engineer may only look
        login(client, email)
        for method, url, body in calls:
            assert _send(client, method, url, body).status_code == 403, url
    assert client.get("/api/categories").status_code == 200
    login(client, REQUESTER)
    for url in (category, subcategory, f"{category}/subcategories"):
        assert client.get(url).status_code == 403


# --- Options for forms ---


def test_requesters_get_only_active_options(
    client: TestClient, db: Session, world: World, lists: dict[str, Any]
) -> None:
    lists["network"].is_active = False
    lists["laptop"].is_active = False
    db.flush()
    login(client, REQUESTER)
    options = client.get("/api/ticket-options").json()
    assert [c["name"] for c in options["categories"]] == ["Hardware"]
    assert options["categories"][0]["name_ar"] == "الأجهزة"
    assert options["categories"][0]["subcategories"] == []
    login(client, AGENT)
    options = client.get("/api/ticket-options").json()
    active = {c["name"]: c["is_active"] for c in options["categories"]}
    assert active == {"Hardware": True, "Network": False}
    client.cookies.clear()
    assert client.get("/api/ticket-options").status_code == 401


# --- On tickets ---


def test_requester_must_choose_a_category(
    client: TestClient, db: Session, world: World, lists: dict[str, Any]
) -> None:
    login(client, REQUESTER)
    refused = _create(client)
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Choose a category."
    created = _create(client, category_id=str(lists["hardware"].id))
    assert created.status_code == 201
    assert created.json()["category"]["name_ar"] == "الأجهزة"
    # Without any active category there is nothing to choose.
    lists["hardware"].is_active = lists["network"].is_active = False
    db.flush()
    assert _create(client).status_code == 201


def test_staff_may_leave_a_ticket_uncategorised_and_filter_it(
    client: TestClient, world: World, lists: dict[str, Any]
) -> None:
    login(client, AGENT)
    assert _create(client, title="No category").status_code == 201
    _create(
        client,
        title="Broken laptop",
        category_id=str(lists["hardware"].id),
        subcategory_id=str(lists["laptop"].id),
        service_id=str(lists["email"].id),
        issue_type_id=str(lists["slow"].id),
        impact="HIGH",
        urgency="LOW",
    )

    def titles(**params: Any) -> list[str]:
        items = client.get("/api/tickets", params=params).json()["items"]
        return sorted(t["title"] for t in items)

    assert titles(uncategorised=True) == ["A problem", "No category"]
    for params in (
        {"category_id": lists["hardware"].id},
        {"subcategory_id": lists["laptop"].id},
        {"service_id": lists["email"].id},
        {"issue_type_id": lists["slow"].id},
        {"impact": "HIGH"},
        {"urgency": "LOW"},
    ):
        assert titles(**params) == ["Broken laptop"], params
    assert titles(category_id=lists["network"].id) == []


def test_wrong_subcategory_is_refused(
    client: TestClient, db: Session, world: World, lists: dict[str, Any]
) -> None:
    login(client, AGENT)
    hardware, wifi = str(lists["hardware"].id), str(lists["wifi"].id)
    response = _create(client, category_id=hardware, subcategory_id=wifi)
    assert response.status_code == 400
    assert "does not belong" in response.json()["detail"]
    assert _create(client, subcategory_id=wifi).status_code == 400
    ticket = _create(client, category_id=hardware).json()
    assert _patch(client, ticket["id"], subcategory_id=wifi).status_code == 400
    # The database refuses it too, whatever the code above does.
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(
            text("UPDATE tickets SET subcategory_id = :sub WHERE id = :id"),
            {"sub": wifi, "id": ticket["id"]},
        )


def test_changing_the_category_clears_the_subcategory(
    client: TestClient, world: World, lists: dict[str, Any]
) -> None:
    login(client, AGENT)
    ticket = _create(
        client,
        category_id=str(lists["hardware"].id),
        subcategory_id=str(lists["laptop"].id),
    ).json()
    changed = _patch(client, ticket["id"], category_id=str(lists["network"].id))
    assert changed.status_code == 200, changed.text
    assert changed.json()["category"]["name"] == "Network"
    assert changed.json()["subcategory"] is None
    last = history(client, ticket["id"])[-1]
    assert last["summary"] == "Category: Hardware → Network; Subcategory: Laptop → none"


def test_inactive_entry_is_refused_on_new_tickets_but_stays_on_old_ones(
    client: TestClient, db: Session, world: World, lists: dict[str, Any]
) -> None:
    login(client, AGENT)
    chosen = {
        "category_id": str(lists["hardware"].id),
        "subcategory_id": str(lists["laptop"].id),
        "service_id": str(lists["email"].id),
        "issue_type_id": str(lists["slow"].id),
    }
    ticket = _create(client, **chosen).json()
    for key in ("hardware", "laptop", "email", "slow"):
        lists[key].is_active = False
    db.flush()
    for field in ("category_id", "service_id", "issue_type_id"):
        refused = _create(client, **{field: chosen[field]})
        assert refused.status_code == 400, field
        assert "deactivated" in refused.json()["detail"]
    # The edit form sends every field back: unchanged ones are accepted.
    saved = _patch(client, ticket["id"], title="New title", **chosen)
    assert saved.status_code == 200, saved.text
    for field in ("category", "subcategory", "service", "issue_type"):
        assert saved.json()[field] is not None


def test_issue_type_is_only_for_incidents(
    client: TestClient, world: World, lists: dict[str, Any]
) -> None:
    login(client, AGENT)
    slow = str(lists["slow"].id)
    refused = _create(client, request_type="QUESTION", issue_type_id=slow)
    assert refused.status_code == 400
    ticket = _create(client, issue_type_id=slow).json()
    changed = _patch(client, ticket["id"], request_type="SERVICE_REQUEST").json()
    assert changed["request_type"] == "SERVICE_REQUEST"
    assert changed["issue_type"] is None


def test_old_type_column_follows_the_request_type(
    client: TestClient, db: Session, world: World
) -> None:
    ticket = make_ticket(db, world)
    login(client, AGENT)
    _patch(client, ticket.id, request_type="SERVICE_REQUEST")
    stored = db.scalar(
        text("SELECT type FROM tickets WHERE id = :id"), {"id": ticket.id}
    )
    assert stored == "FEATURE_REQUEST"
