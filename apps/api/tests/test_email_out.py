"""Sending ticket emails: headers, reply tokens, retries, never twice."""

import smtplib
from contextlib import nullcontext
from datetime import timedelta
from email.message import EmailMessage

import pytest
from sqlalchemy.orm import Session

from app.models.email import OutboundEmail
from app.models.enums import EmailStatus
from app.services import email_out
from app.worker import tasks
from tests.auth_helpers import World


def queued(db: Session, world: World) -> OutboundEmail:
    email = email_out.queue(
        db,
        to=world.customer_a,
        ticket=world.ticket_a,
        subject="New reply: A problem",
        body="Agent wrote: try again.",
    )
    assert email is not None
    db.commit()
    return email


def test_sends_once_with_reply_headers(db: Session, world: World) -> None:
    email = queued(db, world)
    sent: list[EmailMessage] = []
    assert email_out.deliver(db, email.id, sent.append) is True
    assert email_out.deliver(db, email.id, sent.append) is False  # never twice
    [message] = sent
    assert world.customer_a.email in message["To"]
    assert message["Message-ID"] == f"<{email.message_id}>"
    assert message["Auto-Submitted"] == "auto-generated"
    token = email_out.reply_token(email.id)
    assert message["Reply-To"] == f"support+{token}@ticketing.example"
    text = message.get_content()
    assert text.startswith(email_out.REPLY_MARKER)
    assert f"[ref:{token}]" in text
    assert f"/tickets/{world.ticket_a.id}" in text
    assert email.status == EmailStatus.SENT
    assert email.attempts == 1


def test_reply_token_is_signed(db: Session, world: World) -> None:
    email = queued(db, world)
    token = email_out.reply_token(email.id)
    assert len(token) == 42
    assert email_out.read_reply_token(token) == email.id
    assert email_out.read_reply_token(token.upper()) == email.id
    # Change the first letter: the last one has spare bits that decode to
    # the same bytes, so changing it was not always a forgery.
    forged = ("a" if token[0] != "a" else "b") + token[1:]
    assert email_out.read_reply_token(forged) is None
    assert email_out.read_reply_token("not-a-token") is None


def test_worker_retries_then_gives_up(
    db: Session, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = queued(db, world)
    calls: list[EmailMessage] = []

    def down(message: EmailMessage) -> None:
        calls.append(message)
        raise smtplib.SMTPServerDisconnected("mail server down")

    monkeypatch.setattr(tasks, "SessionLocal", lambda: nullcontext(db))
    monkeypatch.setattr(tasks, "send_message", down)
    tasks.send_ticket_email.apply(args=(str(email.id),))
    db.refresh(email)
    assert len(calls) == email_out.MAX_ATTEMPTS
    assert email.status == EmailStatus.FAILED
    assert email.attempts == email_out.MAX_ATTEMPTS
    assert "mail server down" in (email.last_error or "")


def test_worker_sends_after_a_failure(
    db: Session, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = queued(db, world)
    calls: list[EmailMessage] = []

    def flaky(message: EmailMessage) -> None:
        calls.append(message)
        if len(calls) == 1:
            raise ConnectionRefusedError("not yet")

    monkeypatch.setattr(tasks, "SessionLocal", lambda: nullcontext(db))
    monkeypatch.setattr(tasks, "send_message", flaky)
    tasks.send_ticket_email.apply(args=(str(email.id),))
    db.refresh(email)
    assert len(calls) == 2
    assert email.status == EmailStatus.SENT
    assert email.attempts == 2


def test_sweep_finds_only_old_waiting_emails(db: Session, world: World) -> None:
    email = queued(db, world)
    assert email_out.waiting_ids(db, timedelta(minutes=5)) == []
    assert email_out.waiting_ids(db, timedelta(seconds=-5)) == [email.id]
