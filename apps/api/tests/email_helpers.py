"""Build raw emails, the way they arrive in the support mailbox."""

from email.message import EmailMessage
from email.utils import make_msgid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Message
from app.models.email import OutboundEmail
from app.models.ticket import Ticket
from app.models.user import User

SUPPORT = "support@ticketing.example"


def raw_email(
    *,
    sender: str,
    subject: str = "Hello",
    text: str | None = "Hello support",
    html: str | None = None,
    to: str = SUPPORT,
    headers: dict[str, str] | None = None,
    message_id: str | None = None,
) -> bytes:
    message = EmailMessage()
    message["From"] = sender
    message["To"] = to
    message["Subject"] = subject
    message["Message-ID"] = message_id or make_msgid(domain="customer.example")
    for name, value in (headers or {}).items():
        message[name] = value
    if text is not None:
        message.set_content(text)
        if html is not None:
            message.add_alternative(html, subtype="html")
    elif html is not None:
        message.set_content(html, subtype="html")
    return message.as_bytes()


def emails_to(db: Session, user: User, ticket: Ticket) -> list[OutboundEmail]:
    return list(
        db.scalars(
            select(OutboundEmail)
            .where(
                OutboundEmail.user_id == user.id, OutboundEmail.ticket_id == ticket.id
            )
            .order_by(OutboundEmail.created_at, OutboundEmail.id)
        )
    )


def bodies(db: Session, ticket: Ticket) -> list[str]:
    return list(
        db.scalars(
            select(Message.body)
            .where(Message.ticket_id == ticket.id)
            .order_by(Message.created_at, Message.id)
        )
    )
