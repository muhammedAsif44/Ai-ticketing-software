"""Reading the support mailbox: replies join their ticket once, and only once."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.email import InboundEmail, OutboundEmail
from app.models.enums import (
    InboundStatus,
    MessageVisibility,
    TicketSource,
    TicketStatus,
)
from app.models.project import Project
from app.models.ticket import Ticket
from app.services import email_in, email_out, notify
from app.services.email_text import html_to_text, reply_part
from app.services.storage import MemoryStorage
from tests.auth_helpers import World, csrf, login
from tests.email_helpers import SUPPORT, bodies, emails_to, raw_email
from tests.ticket_helpers import make_ticket

S = InboundStatus
STORE = MemoryStorage()


def reply_to(sent: OutboundEmail, text: str, **kw: object) -> bytes:
    """What a mail app sends when the person presses Reply on our email."""
    quoted = "\n".join(f"> {line}" for line in email_out.build_message(sent)
                       .get_content().splitlines())  # fmt: skip
    return raw_email(
        sender=str(kw.pop("sender", sent.to_address)),
        to=str(kw.pop("to", SUPPORT)),
        subject=f"Re: {sent.subject}",
        text=f"{text}\n\nOn Mon, 28 Dec 2026, Support <{SUPPORT}> wrote:\n{quoted}",
        headers={"In-Reply-To": f"<{sent.message_id}>", **kw},  # type: ignore[dict-item]
    )


def staff_reply(db: Session, world: World, ticket: Ticket) -> OutboundEmail:
    """The agent answers on the portal: the customer gets an email."""
    from app.services import messages

    messages.add_message(
        db,
        STORE,
        world.agent_a,
        ticket,
        body="Please try again now.",
        visibility=MessageVisibility.PUBLIC,
        mention_ids=[],
        files=[],
    )
    db.commit()
    [sent] = emails_to(db, world.customer_a, ticket)
    return sent


def handle(db: Session, raw: bytes) -> InboundEmail | None:
    row = email_in.process(db, STORE, raw)
    db.commit()
    return row


def test_reply_joins_the_same_ticket_once(db: Session, world: World) -> None:
    ticket = world.ticket_a
    sent = staff_reply(db, world, ticket)
    raw = reply_to(sent, "Thanks, it works now.")
    row = handle(db, raw)
    assert row is not None and row.status == S.REPLY_ADDED
    assert row.ticket_id == ticket.id
    assert bodies(db, ticket) == ["Please try again now.", "Thanks, it works now."]
    # The same email read again (a retry, a second worker): added only once.
    assert handle(db, raw) is None
    assert bodies(db, ticket) == ["Please try again now.", "Thanks, it works now."]


def test_reply_found_by_signed_token_alone(db: Session, world: World) -> None:
    sent = staff_reply(db, world, world.ticket_a)
    token = email_out.reply_token(sent.id)
    raw = raw_email(
        sender=sent.to_address,
        to=f"support+{token}@ticketing.example",
        subject="About my ticket",
        text="Here is the log you asked for.",
    )
    row = handle(db, raw)
    assert row is not None and row.status == S.REPLY_ADDED
    assert bodies(db, world.ticket_a)[-1] == "Here is the log you asked for."


def test_reply_from_someone_else_is_refused(db: Session, world: World) -> None:
    sent = staff_reply(db, world, world.ticket_a)
    row = handle(
        db, reply_to(sent, "I am not who you think", sender=world.customer_b.email)
    )
    assert row is not None and row.status == S.REJECTED
    assert row.reason == "Not sent by the person we emailed."
    assert bodies(db, world.ticket_a) == ["Please try again now."]


def test_auto_reply_is_ignored_and_starts_no_loop(
    db: Session, world: World, queued_emails: list[uuid.UUID]
) -> None:
    sent = staff_reply(db, world, world.ticket_a)
    before = len(queued_emails)
    raw = reply_to(
        sent, "I am out of the office.", **{"Auto-Submitted": "auto-replied"}
    )
    row = handle(db, raw)
    assert row is not None and row.status == S.IGNORED
    assert bodies(db, world.ticket_a) == ["Please try again now."]
    assert len(queued_emails) == before  # nothing was sent back


@pytest.mark.parametrize(
    ("headers", "subject", "sender"),
    [
        ({"Precedence": "bulk"}, "News", "news@shop.example"),
        ({"List-Id": "<list.example>"}, "Digest", "list@shop.example"),
        ({}, "Automatic reply: away", "a@company-a.example"),
        ({}, "Delivery failed", "MAILER-DAEMON@mx.example"),
        ({}, "Copy", "no-reply@ticketing.example"),  # our own email: a loop
    ],
)
def test_machine_mail_is_ignored(
    db: Session, world: World, headers: dict[str, str], subject: str, sender: str
) -> None:
    row = handle(db, raw_email(sender=sender, subject=subject, headers=headers))
    assert row is not None and row.status == S.IGNORED
    assert row.ticket_id is None


def test_new_email_from_a_contact_makes_a_ticket(
    db: Session, world: World, queued_emails: list[uuid.UUID]
) -> None:
    raw = raw_email(
        sender="A Person <a@company-a.example>",
        subject="Fwd: Login page is blank",
        text="Since this morning the login page is blank.",
    )
    row = handle(db, raw)
    assert row is not None and row.status == S.TICKET_CREATED
    ticket = db.get(Ticket, row.ticket_id)
    assert ticket is not None
    assert ticket.title == "Login page is blank"
    assert ticket.source == TicketSource.EMAIL
    assert ticket.created_by_id == world.customer_a.id
    assert ticket.description == "Since this morning the login page is blank."
    assert emails_to(db, world.agent_a, ticket)  # the team hears about it
    # The receipt is a thread: a reply to it lands on the same ticket.
    [receipt] = emails_to(db, world.customer_a, ticket)
    assert handle(db, reply_to(receipt, "One more detail: it is Chrome."))
    assert bodies(db, ticket) == ["One more detail: it is Chrome."]


def test_unclear_project_waits_for_review(
    client: TestClient, db: Session, world: World
) -> None:
    second = Project(customer=world.customer_a_company, name="A Shop")
    db.add(second)
    db.flush()
    row = handle(
        db, raw_email(sender="a@company-a.example", subject="Where is my order")
    )
    assert row is not None and row.status == S.NEEDS_REVIEW

    login(client, "admin@t.example")
    [item] = client.get("/api/inbound-emails").json()
    assert item["subject"] == "Where is my order"
    assert {p["name"] for p in item["projects"]} == {"A App", "A Shop"}
    url = f"/api/inbound-emails/{row.id}/ticket"
    response = client.post(
        url, headers=csrf(client), json={"project_id": str(second.id)}
    )
    assert response.status_code == 200
    ticket = db.get(Ticket, uuid.UUID(response.json()["ticket_id"]))
    assert ticket is not None and ticket.project_id == second.id
    assert client.get("/api/inbound-emails").json() == []
    again = client.post(url, headers=csrf(client), json={"project_id": str(second.id)})
    assert again.status_code == 409


def test_review_list_is_for_staff_who_can_raise_tickets(
    client: TestClient, db: Session, world: World
) -> None:
    login(client, "a@company-a.example")
    assert client.get("/api/inbound-emails").status_code == 403


def test_dismiss_from_review(client: TestClient, db: Session, world: World) -> None:
    db.add(Project(customer=world.customer_a_company, name="A Shop"))
    db.flush()
    row = handle(db, raw_email(sender="a@company-a.example", subject="Spam?"))
    assert row is not None
    login(client, "admin@t.example")
    url = f"/api/inbound-emails/{row.id}/dismiss"
    assert client.post(url, headers=csrf(client)).status_code == 204
    db.refresh(row)
    assert row.status == S.DISMISSED


def test_unknown_sender_is_ignored(db: Session, world: World) -> None:
    row = handle(db, raw_email(sender="stranger@else.example"))
    assert row is not None and row.status == S.IGNORED
    assert row.reason == "Unknown sender."


def test_html_email_is_stored_as_safe_text(db: Session, world: World) -> None:
    html = (
        "<html><head><style>p{color:red}</style></head><body>"
        "<p>Hello <b>team</b> &amp; friends</p><script>alert('x')</script>"
        "<img src=x onerror=alert(1)><ul><li>one</li><li>two</li></ul></body></html>"
    )
    row = handle(db, raw_email(sender="a@company-a.example", text=None, html=html))
    assert row is not None
    assert row.body == "Hello team & friends\n\n- one\n- two"
    ticket = db.get(Ticket, row.ticket_id)
    assert ticket is not None and "<" not in ticket.description
    assert "alert" not in ticket.description


def test_staff_reply_to_a_note_email_stays_internal(db: Session, world: World) -> None:
    ticket = make_ticket(db, world, owner=world.agent_a)
    from app.models.conversation import Message

    note = Message(
        ticket_id=ticket.id,
        author=world.admin,
        visibility=MessageVisibility.INTERNAL,
        body="Look at this",
    )
    db.add(note)
    db.flush()
    notify.message_added(db, ticket, note, world.admin, [world.agent_a])
    db.commit()
    [sent] = emails_to(db, world.agent_a, ticket)
    row = handle(db, reply_to(sent, "Checked, it is the cache."))
    assert row is not None and row.status == S.REPLY_ADDED
    saved = db.scalars(
        select(Message)
        .where(Message.ticket_id == ticket.id)
        .order_by(Message.created_at)
    ).all()
    assert [(m.body, m.visibility) for m in saved][-1] == (
        "Checked, it is the cache.",
        MessageVisibility.INTERNAL,
    )


def test_customer_reply_by_email_wakes_a_waiting_ticket(
    db: Session, world: World
) -> None:
    ticket = make_ticket(
        db, world, status=TicketStatus.WAITING_CUSTOMER, owner=world.agent_a
    )
    sent = staff_reply(db, world, ticket)
    handle(db, reply_to(sent, "Here is the screenshot."))
    db.refresh(ticket)
    assert ticket.status == TicketStatus.IN_PROGRESS


def test_too_many_emails_from_one_sender(
    db: Session, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "inbound_per_sender_hour", 2)
    statuses = [
        handle(db, raw_email(sender="stranger@else.example", subject=f"n{i}"))
        for i in range(3)
    ]
    last = statuses[-1]
    assert last is not None
    assert last.reason == "Too many emails from this sender in the last hour."


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Thanks!\n\nOn Mon, 28 Dec 2026, Support <s@x.example> wrote:\n> old",
            "Thanks!",
        ),
        (
            "Thanks!\nOn Mon, 28 Dec 2026, Support <\ns@x.example> wrote:\n\n> old",
            "Thanks!",
        ),
        ("Fine now.\n-----Original Message-----\nFrom: support", "Fine now."),
        ("Works.\n> -- Reply above this line --\n> text", "Works."),
        ("Works.\n\n-- \nJohn, Acme", "Works."),
        ("Line one\nline two", "Line one\nline two"),
    ],
)
def test_reply_part_cuts_the_quoted_email(text: str, expected: str) -> None:
    assert reply_part(text) == expected


def test_html_to_text_keeps_no_markup() -> None:
    assert html_to_text("<div>a<br>b</div><blockquote>old</blockquote>") == "a\nb"
