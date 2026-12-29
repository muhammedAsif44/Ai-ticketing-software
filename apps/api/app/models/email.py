"""Email in and out: every ticket email we send, and every email we read."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, str_enum
from app.models.enums import EmailStatus, InboundStatus, MessageVisibility
from app.models.ticket import Ticket
from app.models.user import User


class OutboundEmail(UUIDPrimaryKey, CreatedAt, Base):
    """One email to one person about a ticket.

    Written in the same transaction as the change it reports. The worker sends
    it after that transaction commits, so a rolled-back change sends nothing.
    """

    __tablename__ = "outbound_emails"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    to_address: Mapped[str] = mapped_column(String(320))
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    # A reply to this email gets the same visibility: a note thread stays
    # internal. Internal emails are never sent to customers.
    visibility: Mapped[MessageVisibility] = mapped_column(
        str_enum(MessageVisibility, "outbound_email_visibility")
    )
    # Our Message-ID header without the angle brackets. Replies point at it.
    message_id: Mapped[str] = mapped_column(String(255), unique=True)
    status: Mapped[EmailStatus] = mapped_column(
        str_enum(EmailStatus, "outbound_email_status"),
        server_default=EmailStatus.PENDING,
    )
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    last_error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None]

    ticket: Mapped[Ticket] = relationship()
    user: Mapped[User] = relationship()

    # The worker's "still waiting" sweep reads by status and age.
    __table_args__ = (Index(None, "status", "created_at"),)


class InboundEmail(UUIDPrimaryKey, CreatedAt, Base):
    """One email read from the support mailbox, and what was done with it."""

    __tablename__ = "inbound_emails"

    # The sender's Message-ID, or a hash of the raw email when it has none.
    # Unique: the same email is never handled twice.
    dedupe_key: Mapped[str] = mapped_column(String(255), unique=True)
    message_id: Mapped[str | None] = mapped_column(String(255), index=True)
    from_address: Mapped[str] = mapped_column(String(320))
    from_name: Mapped[str | None] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(300))
    # Plain text only: HTML is turned into text before it is stored.
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[InboundStatus] = mapped_column(
        str_enum(InboundStatus, "inbound_email_status")
    )
    reason: Mapped[str | None] = mapped_column(String(300))
    sender_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    ticket_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tickets.id", ondelete="SET NULL"), index=True
    )
    handled_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    handled_at: Mapped[datetime | None]

    sender: Mapped[User | None] = relationship(foreign_keys=[sender_id])
    ticket: Mapped[Ticket | None] = relationship()

    __table_args__ = (
        Index(None, "status", "created_at"),  # the review list
        Index(None, "from_address", "created_at"),  # the per-sender limit
    )
