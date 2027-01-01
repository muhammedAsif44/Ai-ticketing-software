"""Development only: play the customer's mail app against the test mailbox.

    uv run python -m app.dev_mail new john@acme.example "Printer broken" "It stopped."
    uv run python -m app.dev_mail reply IT-2026-1001 "It works now, thanks."
    uv run python -m app.dev_mail auto-reply IT-2026-1001

`new` sends a brand-new email from that address to the support mailbox, as
if a person wrote to support for the first time. A known, active user gets a
ticket.

`reply` answers the latest ticket email we sent on that ticket, the way a
mail app does (In-Reply-To, quoted text), and delivers it to the local
GreenMail mailbox (docker-compose.yml). The worker reads it within a minute.
Running the same command twice sends the same email twice (same Message-ID):
it must still be added to the ticket only once.
"""

import hashlib
import smtplib
import sys
from email.message import EmailMessage
from email.utils import make_msgid

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models.email import OutboundEmail
from app.models.enums import EmailStatus
from app.models.ticket import Ticket
from app.services.email_out import build_message
from app.services.ticket_number import matches_number

SMTP_HOST, SMTP_PORT = "127.0.0.1", 3025  # GreenMail, see docker-compose.yml


def _latest_sent(number: str) -> OutboundEmail:
    same_ticket = matches_number(number)
    if same_ticket is None:
        sys.exit(f"{number} is not a ticket number.")
    with SessionLocal() as db:
        email = db.scalar(
            select(OutboundEmail)
            .join(Ticket, Ticket.id == OutboundEmail.ticket_id)
            .where(same_ticket, OutboundEmail.status == EmailStatus.SENT)
            .order_by(OutboundEmail.created_at.desc())
            .limit(1)
        )
        if email is None:
            sys.exit(f"No sent email on {number} yet. Reply on the ticket first.")
        build_message(email)  # loads what the quote needs while the session is open
        db.expunge_all()
        return email


def _reply(sent: OutboundEmail, text: str, auto: bool) -> EmailMessage:
    original = build_message(sent)
    settings = get_settings()
    key = hashlib.sha256(f"{sent.id}{text}{auto}".encode()).hexdigest()[:20]
    message = EmailMessage()
    message["From"] = sent.to_address
    message["To"] = str(original["Reply-To"])
    message["Subject"] = f"{'Automatic reply: ' if auto else 'Re: '}{sent.subject}"
    message["Message-ID"] = f"<dev-{key}@customer.example>"
    message["In-Reply-To"] = f"<{sent.message_id}>"
    message["References"] = f"{original['References']} <{sent.message_id}>"
    if auto:
        message["Auto-Submitted"] = "auto-replied"
    quoted = "\n".join(f"> {line}" for line in original.get_content().splitlines())
    wrote = f"On {original['Date'] or 'Mon'}, {settings.mail_from} wrote:"
    message.set_content(f"{text}\n\n{wrote}\n{quoted}\n")
    return message


def new_email(sender: str, subject: str, text: str) -> EmailMessage:
    """A first email from a customer to support: no earlier thread."""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = get_settings().support_email
    message["Subject"] = subject
    message["Message-ID"] = make_msgid(domain="customer.example")
    message.set_content(f"{text}\n")
    return message


def _send(message: EmailMessage) -> None:
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
        # Deliver to the main support mailbox, as real mail servers do with
        # "support+token@": GreenMail would make a separate mailbox for it.
        smtp.send_message(message, to_addrs=[get_settings().support_email])
    print(f"Sent {message['Message-ID']} from {message['From']} to {message['To']}")


def main(argv: list[str]) -> None:
    if get_settings().environment == "production":
        sys.exit("Refusing to run in production.")
    if len(argv) >= 3 and argv[0] == "new":
        body = argv[3] if len(argv) > 3 else "Please help."
        _send(new_email(argv[1], argv[2], body))
        return
    if len(argv) < 2 or argv[0] not in {"reply", "auto-reply"}:
        sys.exit(__doc__)
    auto = argv[0] == "auto-reply"
    text = (
        "I am out of the office." if auto else (argv[2] if len(argv) > 2 else "Thanks!")
    )
    sent = _latest_sent(argv[1])
    _send(_reply(sent, text, auto))


if __name__ == "__main__":
    main(sys.argv[1:])
