"""Replies, internal notes, files and mentions. Privacy is the main point."""

from collections.abc import Iterator, Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Message, StaffRole
from app.services.storage import MemoryStorage, get_storage
from tests.auth_helpers import World, csrf, login

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.7\n" + b"x" * 64


@pytest.fixture
def storage() -> Iterator[MemoryStorage]:
    memory = MemoryStorage()
    app.dependency_overrides[get_storage] = lambda: memory
    yield memory
    app.dependency_overrides.pop(get_storage, None)


def _post(
    client: TestClient,
    ticket_id: object,
    body: str,
    visibility: str = "PUBLIC",
    files: Sequence[tuple[str, bytes]] = (),
    mentions: Sequence[object] = (),
):
    data: dict[str, Any] = {"body": body, "visibility": visibility}
    if mentions:
        data["mention_ids"] = [str(m) for m in mentions]
    return client.post(
        f"/api/tickets/{ticket_id}/messages",
        headers=csrf(client),
        data=data,
        files=[
            ("files", (name, content, "application/octet-stream"))
            for name, content in files
        ],
    )


def _messages(client: TestClient, ticket_id: object) -> list[dict[str, Any]]:
    response = client.get(f"/api/tickets/{ticket_id}/messages")
    assert response.status_code == 200
    return response.json()


def _note_with_file(client: TestClient, world: World) -> str:
    login(client, "agent@t.example")
    response = _post(
        client, world.ticket_a.id, "Check the logs", "INTERNAL", [("log.png", PNG)]
    )
    assert response.status_code == 201, response.text
    return response.json()["attachments"][0]["id"]


def test_timeline_shows_reply_and_note_to_staff(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    login(client, "a@company-a.example")
    response = _post(client, world.ticket_a.id, "  It still fails  ")
    assert response.status_code == 201
    assert response.json()["body"] == "It still fails"
    assert response.json()["from_staff"] is False
    _note_with_file(client, world)
    bodies = [
        (m["visibility"], m["body"]) for m in _messages(client, world.ticket_a.id)
    ]
    assert bodies == [("PUBLIC", "It still fails"), ("INTERNAL", "Check the logs")]
    assert len(storage.objects) == 1


def test_customer_never_gets_internal_note_or_its_file(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    file_id = _note_with_file(client, world)
    login(client, "a@company-a.example")
    assert _messages(client, world.ticket_a.id) == []
    assert client.get(f"/api/attachments/{file_id}/link").status_code == 404
    assert client.get(f"/api/tickets/{world.ticket_a.id}/history").status_code == 403
    assert (
        client.get(f"/api/tickets/{world.ticket_a.id}/mentionable").status_code == 403
    )
    detail = client.get(f"/api/tickets/{world.ticket_a.id}").json()
    assert "Check the logs" not in str(detail)


def test_customer_cannot_write_internal_note(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    login(client, "a@company-a.example")
    assert _post(client, world.ticket_a.id, "secret", "INTERNAL").status_code == 403


def test_public_file_link_works_for_customer(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    login(client, "agent@t.example")
    response = _post(
        client, world.ticket_a.id, "Here is the guide", files=[("guide.pdf", PDF)]
    )
    attachment = response.json()["attachments"][0]
    assert attachment["content_type"] == "application/pdf"
    login(client, "a@company-a.example")
    link = client.get(f"/api/attachments/{attachment['id']}/link")
    assert link.status_code == 200
    assert link.json()["url"].startswith("memory://tickets/")
    assert "expires=60" in link.json()["url"]


def test_other_company_gets_404_for_messages_and_files(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    login(client, "agent@t.example")
    response = _post(client, world.ticket_a.id, "Guide", files=[("guide.pdf", PDF)])
    file_id = response.json()["attachments"][0]["id"]
    login(client, "b@company-b.example")
    assert client.get(f"/api/tickets/{world.ticket_a.id}/messages").status_code == 404
    assert client.get(f"/api/attachments/{file_id}/link").status_code == 404
    assert _post(client, world.ticket_a.id, "hi").status_code == 404


def test_staff_without_note_right_do_not_see_notes(
    client: TestClient, db: Session, world: World, storage: MemoryStorage
) -> None:
    file_id = _note_with_file(client, world)
    world.agent_a.staff_role = StaffRole(
        name="Front desk", permissions={"tickets": ["read", "create"]}
    )
    db.flush()
    login(client, "agent@t.example")
    assert _messages(client, world.ticket_a.id) == []
    assert client.get(f"/api/attachments/{file_id}/link").status_code == 404
    assert _post(client, world.ticket_a.id, "note", "INTERNAL").status_code == 403


def test_too_large_file_is_refused(
    client: TestClient, db: Session, world: World, storage: MemoryStorage
) -> None:
    login(client, "agent@t.example")
    big = b"%PDF-" + b"0" * (10 * 1024 * 1024)
    response = _post(client, world.ticket_a.id, "Big file", files=[("big.pdf", big)])
    assert response.status_code == 413
    assert response.json()["detail"] == "big.pdf is larger than 10 MB."
    assert storage.objects == {}
    count = db.scalar(select(func.count()).select_from(Message))
    assert count == 0


def test_file_with_a_fake_name_is_refused(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    login(client, "agent@t.example")
    response = _post(
        client, world.ticket_a.id, "x", files=[("photo.png", b"MZ\x90\x00program")]
    )
    assert response.status_code == 400
    assert "not allowed" in response.json()["detail"]
    assert storage.objects == {}


def test_at_most_five_files(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    login(client, "agent@t.example")
    files = [(f"p{i}.png", PNG) for i in range(6)]
    response = _post(client, world.ticket_a.id, "x", files=files)
    assert response.status_code == 400
    assert response.json()["detail"] == "Attach at most 5 files at once."


def test_mentions_are_saved_for_staff_on_the_project(
    client: TestClient, world: World, storage: MemoryStorage
) -> None:
    login(client, "agent@t.example")
    response = _post(
        client, world.ticket_a.id, "@Admin look", "INTERNAL", mentions=[world.admin.id]
    )
    assert [p["full_name"] for p in response.json()["mentions"]] == ["Admin"]
    bad = _post(
        client, world.ticket_a.id, "x", "INTERNAL", mentions=[world.customer_a.id]
    )
    assert bad.status_code == 400
    names = [
        p["full_name"]
        for p in client.get(f"/api/tickets/{world.ticket_a.id}/mentionable").json()
    ]
    assert names == ["Admin", "Agent"]


def test_merged_ticket_takes_no_new_messages(
    client: TestClient, db: Session, world: World, storage: MemoryStorage
) -> None:
    from tests.ticket_helpers import make_ticket

    source = make_ticket(db, world, title="Same again")
    source.merged_into_id = world.ticket_a.id
    db.flush()
    login(client, "agent@t.example")
    response = _post(client, source.id, "hello")
    assert response.status_code == 400
