"""The lists that describe a ticket: categories, services and issue types.

Admins manage them on the settings pages. An entry that a ticket uses can be
deactivated but not deleted, so old tickets keep showing it.
"""

import uuid

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship
from sqlalchemy.schema import SchemaItem

from app.models.base import Base, Timestamps, str_enum
from app.models.enums import Level, TicketPriority
from app.models.organisation import NamedRecord


class CatalogueEntry(NamedRecord):
    """A named record with an Arabic name and a place in the list."""

    name_ar: Mapped[str] = mapped_column(String(200))
    sort_order: Mapped[int] = mapped_column(server_default=text("0"))


class Category(CatalogueEntry, Base):
    __tablename__ = "categories"

    subcategories: Mapped[list["Subcategory"]] = relationship(
        back_populates="category",
        order_by="(Subcategory.sort_order, Subcategory.name)",
        # Deleting a category with subcategories is refused by the database.
        passive_deletes="all",
    )


class Subcategory(CatalogueEntry, Base):
    """Second and last level. Stays in its category for good."""

    __tablename__ = "subcategories"

    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT")
    )

    category: Mapped[Category] = relationship(back_populates="subcategories")

    @declared_attr.directive
    def __table_args__(cls) -> tuple[SchemaItem, ...]:
        return (
            # Two categories may both have an "Other".
            Index(
                "uq_subcategories_category_id_name_lower",
                "category_id",
                func.lower(cls.name),
                unique=True,
            ),
            # Lets a ticket's foreign key check the pair (see Ticket).
            UniqueConstraint("id", "category_id"),
        )


class Service(CatalogueEntry, Base):
    """What the ticket is about, for example Email, VPN or Printer."""

    __tablename__ = "services"


class IssueType(CatalogueEntry, Base):
    """How something is failing. Only for incidents."""

    __tablename__ = "issue_types"


class PriorityMatrixCell(Timestamps, Base):
    """One of the nine cells: impact and urgency give a priority."""

    __tablename__ = "priority_matrix"

    impact: Mapped[Level] = mapped_column(
        str_enum(Level, "matrix_impact"), primary_key=True
    )
    urgency: Mapped[Level] = mapped_column(
        str_enum(Level, "matrix_urgency"), primary_key=True
    )
    priority: Mapped[TicketPriority] = mapped_column(
        str_enum(TicketPriority, "matrix_priority")
    )
