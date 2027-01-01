"""Unused since the move to one organisation; kept so the tables stay
until a later release drops them (project rule 6)."""

import uuid

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey
from app.models.customer import Customer
from app.models.user import User


class Project(UUIDPrimaryKey, Timestamps, Base):
    """Work for one customer. A customer can have many projects."""

    __tablename__ = "projects"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    customer: Mapped[Customer] = relationship()
    members: Mapped[list[User]] = relationship(secondary="project_members")

    __table_args__ = (
        # Also serves as the index for customer_id lookups.
        UniqueConstraint("customer_id", "name"),
    )


class ProjectMember(CreatedAt, Base):
    """Staff (admins and agents) on a project's team."""

    __tablename__ = "project_members"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
