"""Replies, private notes, files, history, saved replies, ratings, notifications."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import MessageVisibility
from app.models.user import User


class Message(UUIDPrimaryKey, Timestamps, Base):
    """A reply (PUBLIC) or a private staff note (INTERNAL) on a ticket."""

    __tablename__ = "messages"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE")
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    visibility: Mapped[MessageVisibility] = mapped_column(
        str_enum(MessageVisibility, "message_visibility")
    )
    body: Mapped[str] = mapped_column(Text)
    edited_at: Mapped[datetime | None]

    author: Mapped[User] = relationship(lazy="joined")
    # Files are added as their own rows (with message_id), so this list only reads.
    attachments: Mapped[list["Attachment"]] = relationship(
        lazy="selectin", order_by="Attachment.file_name", viewonly=True
    )
    mentions: Mapped[list[User]] = relationship(
        secondary="message_mentions", lazy="selectin", order_by=User.full_name
    )

    # Conversation is always read per ticket, oldest first.
    __table_args__ = (Index(None, "ticket_id", "created_at"),)


class MessageMention(Base):
    """A staff member named with @ in a message."""

    __tablename__ = "message_mentions"

    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True, index=True
    )


class Attachment(UUIDPrimaryKey, CreatedAt, Base):
    """A file stored in S3. The database keeps only its details and key."""

    __tablename__ = "attachments"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True
    )
    # Optional: the file may belong to one message. If that message is
    # deleted, the file stays on the ticket.
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("messages.id", ondelete="SET NULL"), index=True
    )
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    file_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True)

    __table_args__ = (CheckConstraint("size_bytes >= 0", name="size_not_negative"),)


class ActivityLog(UUIDPrimaryKey, CreatedAt, Base):
    """Who did what, and when. Rows are only ever added, never changed."""

    __tablename__ = "activity_logs"

    # Empty for events that are not about one ticket.
    ticket_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE")
    )
    # Empty when the system did it (for example an automatic close).
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    action: Mapped[str] = mapped_column(String(64))  # e.g. "ticket.created"
    details: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))

    __table_args__ = (Index(None, "ticket_id", "created_at"),)


class SavedReply(UUIDPrimaryKey, Timestamps, Base):
    """Reusable answer text for agents."""

    __tablename__ = "saved_replies"

    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    # False: only the author sees it. True: every agent sees it.
    is_shared: Mapped[bool] = mapped_column(server_default=text("false"))

    created_by: Mapped[User] = relationship(lazy="joined")


class Rating(UUIDPrimaryKey, CreatedAt, Base):
    """The customer's score after a ticket is resolved. One per ticket."""

    __tablename__ = "ratings"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), unique=True
    )
    rated_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    score: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (CheckConstraint("score BETWEEN 1 AND 5", name="score_1_to_5"),)


class Notification(UUIDPrimaryKey, CreatedAt, Base):
    """An in-app message for one user."""

    __tablename__ = "notifications"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    ticket_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(64))  # e.g. "ticket.assigned"
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(Text)
    read_at: Mapped[datetime | None]

    # "My unread notifications" is the common query.
    __table_args__ = (Index(None, "user_id", "read_at"),)
