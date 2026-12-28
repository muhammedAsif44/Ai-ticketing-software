import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.rate_limit import get_redis
from app.core.security import create_token, new_csrf_token
from app.main import app
from app.services import auth as auth_service
from tests.auth_helpers import PASSWORD, World, build_world, csrf, login

SentEmail = tuple[str, str, str]


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    """API client on the test session. https so Secure cookies are sent."""
    # Fresh rate-limit counters (Redis database 15). redis types are incomplete.
    get_redis().flushdb()  # pyright: ignore[reportUnknownMemberType]
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def world(db: Session) -> World:
    return build_world(db)


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[SentEmail]:
    """Catch emails instead of sending them."""
    sent: list[SentEmail] = []

    def fake_send(to: str, subject: str, body: str) -> None:
        sent.append((to, subject, body))

    monkeypatch.setattr("app.routers.auth.send_email", fake_send)
    monkeypatch.setattr("app.routers.users.send_email", fake_send)
    return sent


def _token_from(body: str) -> str:
    return body.split("token=")[1].split()[0]


# --- Login ---


def test_login_sets_secure_cookies_and_me_works(
    client: TestClient, world: World
) -> None:
    response = login(client, "admin@t.example")

    assert response.status_code == 200
    assert response.json()["role"] == "ADMIN"
    set_cookie = ";".join(response.headers.get_list("set-cookie")).lower()
    assert "access_token=" in set_cookie and "refresh_token=" in set_cookie
    assert "httponly" in set_cookie and "secure" in set_cookie
    assert "samesite=lax" in set_cookie
    assert client.get("/api/auth/me").json()["email"] == "admin@t.example"


def test_wrong_password_is_refused(client: TestClient, world: World) -> None:
    response = login(client, "admin@t.example", "Wrong-password-1")
    assert response.status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_unknown_email_gets_the_same_answer(client: TestClient, world: World) -> None:
    wrong_password = login(client, "admin@t.example", "Wrong-password-1")
    unknown = login(client, "nobody@t.example")
    assert unknown.status_code == 401
    assert unknown.json() == wrong_password.json()


def test_disabled_user_cannot_log_in(client: TestClient, world: World) -> None:
    assert login(client, "gone@t.example").status_code == 401


def test_disabling_a_user_ends_their_session(
    client: TestClient, world: World, db: Session
) -> None:
    login(client, "agent@t.example")
    world.agent_a.is_active = False
    db.flush()
    assert client.get("/api/auth/me").status_code == 401


def test_expired_access_token_is_refused(world: World) -> None:
    token, _ = create_token(
        user_id=world.admin.id,
        session_id=uuid.uuid4(),
        token_type="access",
        csrf=new_csrf_token(),
        lifetime=timedelta(minutes=15),
        now=datetime.now(UTC) - timedelta(hours=1),
    )
    with TestClient(app, base_url="https://testserver") as fresh:
        response = fresh.get(
            "/api/auth/me", headers={"Cookie": f"access_token={token}"}
        )
    assert response.status_code == 401


def test_forged_token_is_refused(client: TestClient, world: World) -> None:
    login(client, "customer@x.example")  # nothing set
    forged = "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxIn0."  # alg "none", no signature
    response = client.get("/api/auth/me", headers={"Cookie": f"access_token={forged}"})
    assert response.status_code == 401


def test_login_is_rate_limited(client: TestClient, world: World) -> None:
    for _ in range(5):
        assert login(client, "admin@t.example", "Wrong-password-1").status_code == 401
    blocked = login(client, "admin@t.example")  # even the right password now
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0


# --- Refresh and logout ---


def test_refresh_gives_new_tokens(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    old_refresh = client.cookies.get("refresh_token")

    response = client.post("/api/auth/refresh", headers=csrf(client))

    assert response.status_code == 200
    assert client.cookies.get("refresh_token") != old_refresh
    assert client.get("/api/auth/me").status_code == 200


def test_refresh_needs_csrf_header(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    assert client.post("/api/auth/refresh").status_code == 403


def test_reused_refresh_token_ends_the_session(
    client: TestClient, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(auth_service, "REUSE_GRACE", timedelta(0))
    login(client, "admin@t.example")
    stolen = client.cookies.get("refresh_token")
    stolen_csrf = csrf(client)
    client.post("/api/auth/refresh", headers=csrf(client))  # real user refreshes

    with TestClient(app, base_url="https://testserver") as attacker:
        replay = attacker.post(
            "/api/auth/refresh",
            headers={**stolen_csrf, "Cookie": f"refresh_token={stolen}"},
        )
    assert replay.status_code == 401
    # The whole session is ended, so the real user is signed out too.
    assert client.get("/api/auth/me").status_code == 401


def test_logout_ends_the_session(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    access = client.cookies.get("access_token")

    assert client.post("/api/auth/logout", headers=csrf(client)).status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    # A copy of the old access token does not work either.
    reused = client.get("/api/auth/me", headers={"Cookie": f"access_token={access}"})
    assert reused.status_code == 401


# --- Roles and data ---


def test_agent_cannot_open_admin_pages(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    assert client.get("/api/users").status_code == 403


def test_customer_cannot_open_admin_pages(client: TestClient, world: World) -> None:
    login(client, "a@company-a.example")
    assert client.get("/api/users").status_code == 403


def test_admin_can_list_users(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.get("/api/users")
    assert response.status_code == 200
    assert "admin@t.example" in {u["email"] for u in response.json()}


def test_customer_a_cannot_read_customer_b_data(
    client: TestClient, world: World
) -> None:
    me = login(client, "a@company-a.example").json()
    assert me["customer_id"] == str(world.customer_a_company.id)

    listed = {t["id"] for t in client.get("/api/tickets").json()}
    assert listed == {str(world.ticket_a.id)}
    assert client.get(f"/api/tickets/{world.ticket_a.id}").status_code == 200
    # 404, not 403: customer A cannot even tell that the ticket exists.
    assert client.get(f"/api/tickets/{world.ticket_b.id}").status_code == 404


def test_agent_sees_only_own_projects(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    listed = {t["id"] for t in client.get("/api/tickets").json()}
    assert listed == {str(world.ticket_a.id)}
    assert client.get(f"/api/tickets/{world.ticket_b.id}").status_code == 404


def test_admin_sees_every_ticket(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    listed = {t["id"] for t in client.get("/api/tickets").json()}
    assert {str(world.ticket_a.id), str(world.ticket_b.id)} <= listed


def test_not_signed_in_gets_401(client: TestClient, world: World) -> None:
    assert client.get("/api/tickets").status_code == 401
    assert client.get(f"/api/tickets/{world.ticket_a.id}").status_code == 401


# --- Password reset ---


def test_password_reset_flow(
    client: TestClient, world: World, outbox: list[SentEmail]
) -> None:
    login(client, "agent@t.example")  # an older session that must end
    old_session = TestClient(app, base_url="https://testserver")
    old_session.cookies = client.cookies

    answer = client.post(
        "/api/auth/password-reset/request", json={"email": "agent@t.example"}
    )
    assert answer.status_code == 202
    assert len(outbox) == 1 and outbox[0][0] == "agent@t.example"
    token = _token_from(outbox[0][2])

    new_password = "A-brand-new-password-9"
    confirm = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "new_password": new_password},
    )
    assert confirm.status_code == 204
    assert old_session.get("/api/auth/me").status_code == 401  # signed out
    assert login(client, "agent@t.example").status_code == 401  # old password
    assert login(client, "agent@t.example", new_password).status_code == 200

    reused = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "new_password": "Another-password-10"},
    )
    assert reused.status_code == 400  # links work only once


def test_password_reset_does_not_reveal_unknown_emails(
    client: TestClient, world: World, outbox: list[SentEmail]
) -> None:
    known = client.post(
        "/api/auth/password-reset/request", json={"email": "admin@t.example"}
    )
    unknown = client.post(
        "/api/auth/password-reset/request", json={"email": "nobody@t.example"}
    )
    assert known.json() == unknown.json()
    assert [to for to, _, _ in outbox] == ["admin@t.example"]


def test_short_new_password_is_refused(client: TestClient, world: World) -> None:
    response = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": "x" * 40, "new_password": "short"},
    )
    assert response.status_code == 422


# --- Invite ---


def test_admin_invites_customer_who_sets_password(
    client: TestClient, world: World, outbox: list[SentEmail]
) -> None:
    login(client, "admin@t.example")
    invite = client.post(
        "/api/users/invite",
        headers=csrf(client),
        json={
            "email": "new@company-a.example",
            "full_name": "New Person",
            "role": "CUSTOMER",
            "customer_id": str(world.customer_a_company.id),
        },
    )
    assert invite.status_code == 201
    assert invite.json()["customer_id"] == str(world.customer_a_company.id)
    token = _token_from(outbox[0][2])

    accept = client.post(
        "/api/auth/invite/accept",
        json={"token": token, "password": PASSWORD},
    )
    assert accept.status_code == 204
    assert login(client, "new@company-a.example").status_code == 200


def test_invite_needs_csrf_header(client: TestClient, world: World) -> None:
    login(client, "admin@t.example")
    response = client.post(
        "/api/users/invite",
        json={"email": "x@t.example", "full_name": "X", "role": "AGENT"},
    )
    assert response.status_code == 403


def test_agent_cannot_invite(client: TestClient, world: World) -> None:
    login(client, "agent@t.example")
    response = client.post(
        "/api/users/invite",
        headers=csrf(client),
        json={"email": "x@t.example", "full_name": "X", "role": "ADMIN"},
    )
    assert response.status_code == 403


def test_invite_rejects_duplicate_email_and_bad_role_data(
    client: TestClient, world: World, outbox: list[SentEmail]
) -> None:
    login(client, "admin@t.example")
    duplicate = client.post(
        "/api/users/invite",
        headers=csrf(client),
        json={"email": "AGENT@t.example", "full_name": "Copy", "role": "AGENT"},
    )
    assert duplicate.status_code == 409
    customer_without_company = client.post(
        "/api/users/invite",
        headers=csrf(client),
        json={"email": "c@t.example", "full_name": "C", "role": "CUSTOMER"},
    )
    assert customer_without_company.status_code == 422
    assert outbox == []
