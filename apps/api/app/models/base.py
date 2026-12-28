"""Shared base class and column helpers for every database table."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, Enum, MetaData, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Fixed names for every index and constraint. Alembic needs stable names to
# drop or change a constraint in a later migration.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    # Python type -> database type, used when a column gives no explicit type.
    type_annotation_map = {
        datetime: DateTime(timezone=True),  # always timestamptz (UTC)
        dict[str, Any]: JSONB,
    }


def str_enum[E: StrEnum](enum_cls: type[E], name: str) -> Enum:
    """Store a Python StrEnum as VARCHAR(32) plus a CHECK constraint.

    Not a native Postgres ENUM: a CHECK constraint is easy to change in a
    later migration, a native ENUM is not.
    """
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        validate_strings=True,
    )


class UUIDPrimaryKey:
    """Adds `id`: a UUID made by Postgres 18 `uuidv7()` (time-ordered)."""

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("uuidv7()"), sort_order=-100
    )


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), sort_order=100
    )


class Timestamps(CreatedAt):
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), sort_order=101
    )
