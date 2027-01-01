import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Sequence,
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.config import get_settings
from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey, str_enum
from app.models.catalogue import Category, IssueType, Service, Subcategory
from app.models.enums import (
    Level,
    RequestType,
    TicketPriority,
    TicketSource,
    TicketStatus,
    TicketType,
)
from app.models.organisation import Department, Location, Team
from app.models.user import User

if TYPE_CHECKING:
    from app.models.conversation import Rating

# Ticket numbers come from a database sequence: unique, never reused,
# safe when two tickets are created at the same moment. It never restarts, so
# the year in IT-2026-1045 is only for people to read.
ticket_number_seq = Sequence("ticket_number_seq", start=1001, metadata=Base.metadata)

# What the old `type` column gets for each request type.
OLD_TYPE = {
    RequestType.INCIDENT: TicketType.BUG,
    RequestType.SERVICE_REQUEST: TicketType.FEATURE_REQUEST,
    RequestType.QUESTION: TicketType.SUPPORT_QUESTION,
}


class Tag(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "tags"

    name: Mapped[str] = mapped_column(String(50))

    __table_args__ = (Index("uq_tags_name_lower", func.lower(name), unique=True),)


class Ticket(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "tickets"

    number: Mapped[int] = mapped_column(
        BigInteger, server_default=ticket_number_seq.next_value(), unique=True
    )
    # The year it was raised, in the support team's time zone. Never changes.
    # The default is only for the previous release, which does not send it.
    number_year: Mapped[int] = mapped_column(
        SmallInteger, server_default=text("EXTRACT(year FROM now())")
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    # Set by set_old_type below. See TicketType.
    type: Mapped[TicketType] = mapped_column(str_enum(TicketType, "ticket_type"))
    request_type: Mapped[RequestType] = mapped_column(
        str_enum(RequestType, "ticket_request_type"),
        server_default=RequestType.QUESTION,
    )
    # No category: "Not categorised", for example a ticket from an email.
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )
    subcategory_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"), index=True
    )
    issue_type_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("issue_types.id", ondelete="RESTRICT"), index=True
    )
    # Both empty on tickets older than the priority matrix.
    impact: Mapped[Level | None] = mapped_column(str_enum(Level, "ticket_impact"))
    urgency: Mapped[Level | None] = mapped_column(str_enum(Level, "ticket_urgency"))
    priority: Mapped[TicketPriority] = mapped_column(
        str_enum(TicketPriority, "ticket_priority")
    )
    # Staff set the priority by hand: impact and urgency no longer change it.
    priority_overridden: Mapped[bool] = mapped_column(server_default=text("false"))
    priority_override_reason: Mapped[str | None] = mapped_column(String(500))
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

    category: Mapped[Category | None] = relationship()
    # Its foreign key is the pair (subcategory, category), so the join is
    # written out: this relationship only sets subcategory_id.
    subcategory: Mapped[Subcategory | None] = relationship(
        primaryjoin="Ticket.subcategory_id == Subcategory.id",
        foreign_keys=[subcategory_id],
    )
    service: Mapped[Service | None] = relationship()
    issue_type: Mapped[IssueType | None] = relationship()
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
        # The database itself refuses a subcategory of another category. The
        # pair is not checked when category_id is empty, hence the CHECK.
        ForeignKeyConstraint(
            ["subcategory_id", "category_id"],
            ["subcategories.id", "subcategories.category_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "subcategory_id IS NULL OR category_id IS NOT NULL",
            name="subcategory_needs_category",
        ),
        CheckConstraint(
            "(impact IS NULL) = (urgency IS NULL)", name="impact_with_urgency"
        ),
        CheckConstraint(
            "priority_overridden = (priority_override_reason IS NOT NULL)",
            name="override_has_reason",
        ),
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

    @validates("request_type")
    def set_old_type(self, _key: str, value: RequestType) -> RequestType:
        """Runs on every `ticket.request_type = ...`, like a setter in a class."""
        self.type = OLD_TYPE[value]
        return value

    @property
    def display_number(self) -> str:
        return f"{get_settings().ticket_prefix}-{self.number_year}-{self.number}"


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
