"""The organisation: departments, locations and support teams."""

import uuid

from sqlalchemy import ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship
from sqlalchemy.schema import SchemaItem

from app.models.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey
from app.models.user import User


class NamedRecord(UUIDPrimaryKey, Timestamps):
    """An entry people pick from a list. Deactivated, never deleted."""

    __tablename__: str

    name: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    # declared_attr: built once per table, so each gets its own index name.
    @declared_attr.directive
    def __table_args__(cls) -> tuple[SchemaItem, ...]:
        return (
            Index(
                f"uq_{cls.__tablename__}_name_lower", func.lower(cls.name), unique=True
            ),
        )


class Department(NamedRecord, Base):
    __tablename__ = "departments"


class Location(NamedRecord, Base):
    __tablename__ = "locations"


class Team(NamedRecord, Base):
    """A support team that tickets are assigned to."""

    __tablename__ = "teams"

    description: Mapped[str] = mapped_column(String(500), server_default="")

    members: Mapped[list[User]] = relationship(secondary="team_members")


class TeamMember(CreatedAt, Base):
    __tablename__ = "team_members"

    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
