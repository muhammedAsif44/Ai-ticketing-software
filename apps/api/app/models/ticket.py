import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    ForeignKey,
    Index,
    Sequence,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import TicketPriority, TicketSource, TicketStatus, TicketType
from app.models.organisation import Department, Location, Team
from app.models.user import User

if TYPE_CHECKING:
    from app.models.conversation import Rating

# Ticket numbers come from a database sequence: unique, never reused,
# safe when two tickets are created at the same moment. Shown as TKT-1001.
ticket_number_seq = Sequence("ticket_number_seq", start=1001, metadata=Base.metadata)


class Tag(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "tags"

    name: Mapped[str] = mapped_column(String(50))

    __table_args__ = (Index("uq_tags_name_lower", func.lower(name), unique=True),)


class Ticket(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "tickets"

    number: Mapped[int] = mapped_column(
        BigInteger, server_default=ticket_number_seq.next_value(), unique=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    type: Mapped[TicketType] = mapped_column(str_enum(TicketType, "ticket_type"))
    priority: Mapped[TicketPriority] = mapped_column(
        str_enum(TicketPriority, "ticket_priority")
    )
    status: Mapped[TicketStatus] = mapped_column(
        str_enum(TicketStatus, "ticket_status"), server_default=TicketStatus.NEW
    )
    source: Mapped[TicketSource] = mapped_column(
        str_enum(TicketSource, "ticket_source")
    )
    # Unused since the move to one organisation. Drop in a later release,
    # with the customer and project tables.
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT")
    )
    team_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("teams.id", ondelete="RESTRICT")
    )
    # Where the request comes from. Defaults to the requester's own.
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), index=True
    )
    # The one person responsible. Helpers go in ticket_assignees.
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    due_at: Mapped[datetime | None]
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tickets.id", ondelete="RESTRICT"), index=True
    )
    reopen_count: Mapped[int] = mapped_column(server_default=text("0"))
    # Extra per-company fields. Shape is checked by app.schemas.custom_fields.
    custom_fields: Mapped[dict[str, Any]] = mapped_column(
        server_default=text("'{}'::jsonb")
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    resolved_at: Mapped[datetime | None]
    closed_at: Mapped[datetime | None]
    # Words of the title (weight A) and description (B), kept up to date by
    # PostgreSQL itself. Not loaded unless asked for.
    search_vector: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(title, '')), 'A') || "
            "setweight(to_tsvector('english', coalesce(description, '')), 'B')",
            persisted=True,
        ),
        deferred=True,
    )

    team: Mapped[Team | None] = relationship()
    department: Mapped[Department | None] = relationship()
    location: Mapped[Location | None] = relationship()
    owner: Mapped[User | None] = relationship(foreign_keys=[owner_id])
    # The requester: who the ticket is for, even when staff typed it in.
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])
    # Points at another ticket in the same table. remote_side says "the other
    # end is that ticket's id", so SQLAlchemy knows which side is the parent.
    merged_into: Mapped["Ticket | None"] = relationship(
        foreign_keys=[merged_into_id], remote_side="Ticket.id"
    )
    assignees: Mapped[list[User]] = relationship(secondary="ticket_assignees")
    tags: Mapped[list[Tag]] = relationship(secondary="ticket_tags")
    # The customer's score after closing, if they gave one.
    rating: Mapped["Rating | None"] = relationship(viewonly=True, uselist=False)

    __table_args__ = (
        CheckConstraint("reopen_count >= 0", name="reopen_count_not_negative"),
        CheckConstraint("merged_into_id <> id", name="not_merged_into_self"),
        Index(None, "project_id", "status"),
        Index(None, "team_id", "status"),
        Index(None, "owner_id", "status"),
        Index(None, "created_by_id"),
        Index(None, "search_vector", postgresql_using="gin"),
        Index(None, "created_at"),
        # Small, fast index for the "Overdue" list: only open tickets.
        Index(
            "ix_tickets_due_at_open",
            "due_at",
            postgresql_where=text("status NOT IN ('RESOLVED', 'CLOSED')"),
        ),
    )

    @property
    def display_number(self) -> str:
        return f"TKT-{self.number}"


class TicketAssignee(CreatedAt, Base):
    """Helpers on a ticket, in addition to the owner."""

    __tablename__ = "ticket_assignees"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True, index=True
    )


class TicketTag(Base):
    __tablename__ = "ticket_tags"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True
    )
