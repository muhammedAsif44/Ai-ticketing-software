"""Unused since the move to one organisation; kept so the tables stay
until a later release drops them (project rule 6)."""

import uuid

from sqlalchemy import ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPrimaryKey
from app.models.user import User


class Customer(UUIDPrimaryKey, Timestamps, Base):
    """A client company."""

    __tablename__ = "customers"

    name: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))

    # "Contact" in quotes: that class is defined further down this file.
    contacts: Mapped[list["Contact"]] = relationship(back_populates="customer")

    __table_args__ = (Index("uq_customers_name_lower", func.lower(name), unique=True),)


class Contact(UUIDPrimaryKey, Timestamps, Base):
    """A person at a customer company. Each contact signs in as one user."""

    __tablename__ = "contacts"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    # unique: one user belongs to exactly one company.
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), unique=True
    )
    phone: Mapped[str | None] = mapped_column(String(50))
    job_title: Mapped[str | None] = mapped_column(String(100))

    customer: Mapped[Customer] = relationship(back_populates="contacts")
    user: Mapped[User] = relationship()
