"""Customers (client companies) and their contacts."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Contact, Customer
from app.services.errors import ConflictError
from app.services.unique import unique_or_raise
from tests.auth_helpers import PASSWORD, SentEmail, World, csrf, login, token_from


def _contact_id(db: Session, world: World) -> uuid.UUID:
    contact = db.scalar(select(Contact).where(Contact.user_id == world.customer_a.id))
    assert contact is not None
    return contact.id


def _company_b_id(db: Session) -> uuid.UUID:
    company = db.scalar(select(Customer).where(Customer.name == "Company B"))
    assert company is not None
    return company.id


# --- Customers ---


def test_admin_creates_customer(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.post(
        "/api/customers", headers=csrf(client), json={"name": "  Initech  "}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Initech"
    assert body["is_active"] is True
    assert body["contact_count"] == 0 and body["project_count"] == 0


def test_duplicate_customer_name_in_any_case_is_409(
    client: TestClient, world: World
) -> None:
    login(client, "admin@t.example")
    response = client.post(
        "/api/customers", headers=csrf(client), json={"name": "company a"}
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A customer with this name already exists."


def test_empty_customer_name_is_422(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.post("/api/customers", headers=csrf(client), json={"name": " "})
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Name cannot be empty."


def test_race_on_unique_name_still_gives_conflict(db: Session) -> None:
    db.add(Customer(name="Twin"))
    db.flush()
    with (
        pytest.raises(ConflictError, match="Taken"),
        unique_or_raise(db, ConflictError("Taken")),
    ):
        db.add(Customer(name="TWIN"))
    # The session still works after the failed insert.
    assert db.scalar(select(Customer.name).where(Customer.name == "Twin")) == "Twin"


def test_agent_sees_only_customers_of_own_projects(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "agent@t.example")
    response = client.get("/api/customers")
    assert response.status_code == 200
    assert [c["name"] for c in response.json()["items"]] == ["Company A"]
    assert client.get(f"/api/customers/{_company_b_id(db)}").status_code == 404


def test_agent_cannot_create_customer(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    response = client.post("/api/customers", headers=csrf(client), json={"name": "X"})
    assert response.status_code == 403


def test_customer_user_cannot_list_customers(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    assert client.get("/api/customers").status_code == 403


def test_search_and_paging(client: TestClient, world: World, db: Session) -> None:
    db.add_all([Customer(name=f"Acme {n}") for n in (1, 2, 3)])
    db.flush()
    login(client, "admin@t.example")

    first = client.get("/api/customers", params={"search": "ACME", "page_size": 2})
    assert first.json()["total"] == 3
    assert [c["name"] for c in first.json()["items"]] == ["Acme 1", "Acme 2"]
    second = client.get(
        "/api/customers", params={"search": "acme", "page_size": 2, "page": 2}
    )
    assert [c["name"] for c in second.json()["items"]] == ["Acme 3"]


def test_search_treats_percent_as_text(
    client: TestClient, world: World, db: Session
) -> None:
    db.add_all([Customer(name="50% Club"), Customer(name="500 Club")])
    db.flush()
    login(client, "admin@t.example")
    response = client.get("/api/customers", params={"search": "50%"})
    assert [c["name"] for c in response.json()["items"]] == ["50% Club"]


def test_deactivate_and_status_filter(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "admin@t.example")
    company_b = _company_b_id(db)
    patch = client.patch(
        f"/api/customers/{company_b}", headers=csrf(client), json={"is_active": False}
    )
    assert patch.status_code == 200 and patch.json()["is_active"] is False

    def names(status: str | None) -> list[str]:
        params = {"status": status} if status else {}
        return [
            c["name"]
            for c in client.get("/api/customers", params=params).json()["items"]
        ]

    assert names(None) == ["Company A"]
    assert names("inactive") == ["Company B"]
    assert names("all") == ["Company A", "Company B"]


def test_rename_to_existing_name_is_409(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "admin@t.example")
    response = client.patch(
        f"/api/customers/{_company_b_id(db)}",
        headers=csrf(client),
        json={"name": "Company A"},
    )
    assert response.status_code == 409


def test_customer_counts(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    company_a = client.get(f"/api/customers/{world.customer_a_company.id}").json()
    assert company_a["contact_count"] == 1
    assert company_a["project_count"] == 1


def test_deactivated_customer_blocks_its_contacts(
    client: TestClient, world: World
) -> None:
    login(client, "admin@t.example")
    url = f"/api/customers/{world.customer_a_company.id}"
    client.patch(url, headers=csrf(client), json={"is_active": False})
    assert login(client, "a@company-a.example").status_code == 401

    login(client, "admin@t.example")
    client.patch(url, headers=csrf(client), json={"is_active": True})
    assert login(client, "a@company-a.example").status_code == 200


# --- Contacts ---


def test_admin_adds_contact_who_accepts_the_invite(
    client: TestClient, world: World, outbox: list[SentEmail]
) -> None:
    login(client, "admin@t.example")
    response = client.post(
        f"/api/customers/{world.customer_a_company.id}/contacts",
        headers=csrf(client),
        json={
            "email": "peter@company-a.example",
            "full_name": "Peter Gibbons",
            "phone": "+1 555 0100",
            "job_title": "Engineer",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "peter@company-a.example"
    assert body["phone"] == "+1 555 0100"
    assert body["has_password"] is False
    assert outbox[0][0] == "peter@company-a.example"

    accept = client.post(
        "/api/auth/invite/accept",
        json={"token": token_from(outbox[0][2]), "password": PASSWORD},
    )
    assert accept.status_code == 204
    me = login(client, "peter@company-a.example").json()
    assert me["customer_id"] == str(world.customer_a_company.id)


def test_duplicate_contact_email_is_409(
    client: TestClient, world: World, outbox: list[SentEmail]
) -> None:
    login(client, "admin@t.example")
    response = client.post(
        f"/api/customers/{world.customer_a_company.id}/contacts",
        headers=csrf(client),
        json={"email": "AGENT@t.example", "full_name": "Copy"},
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "A user with this email already exists."
    assert outbox == []


def test_contact_for_inactive_customer_is_400(
    client: TestClient, world: World, db: Session
) -> None:
    company_b = db.get(Customer, _company_b_id(db))
    assert company_b is not None
    company_b.is_active = False
    db.flush()
    login(client, "admin@t.example")
    response = client.post(
        f"/api/customers/{company_b.id}/contacts",
        headers=csrf(client),
        json={"email": "x@company-b.example", "full_name": "X"},
    )
    assert response.status_code == 400
    assert "deactivated" in response.json()["detail"]


def test_contact_for_unknown_customer_is_404(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.post(
        f"/api/customers/{uuid.uuid4()}/contacts",
        headers=csrf(client),
        json={"email": "x@t.example", "full_name": "X"},
    )
    assert response.status_code == 404


def test_deactivated_contact_cannot_sign_in(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "admin@t.example")
    response = client.patch(
        f"/api/contacts/{_contact_id(db, world)}",
        headers=csrf(client),
        json={"is_active": False},
    )
    assert response.status_code == 200 and response.json()["is_active"] is False
    assert login(client, "a@company-a.example").status_code == 401


def test_patch_contact_changes_only_sent_fields(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "admin@t.example")
    url = f"/api/contacts/{_contact_id(db, world)}"
    client.patch(url, headers=csrf(client), json={"phone": "123", "job_title": "CTO"})
    response = client.patch(url, headers=csrf(client), json={"phone": None})
    body = response.json()
    assert body["phone"] is None
    assert body["job_title"] == "CTO"
    assert body["full_name"] == world.customer_a.full_name


def test_agent_lists_contacts_of_own_customers_only(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "agent@t.example")
    own = client.get(f"/api/customers/{world.customer_a_company.id}/contacts")
    assert [c["email"] for c in own.json()["items"]] == ["a@company-a.example"]
    other = client.get(f"/api/customers/{_company_b_id(db)}/contacts")
    assert other.status_code == 404


def test_agent_cannot_edit_contact(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "agent@t.example")
    response = client.patch(
        f"/api/contacts/{_contact_id(db, world)}",
        headers=csrf(client),
        json={"is_active": False},
    )
    assert response.status_code == 403
