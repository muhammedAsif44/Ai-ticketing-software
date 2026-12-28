"""Custom roles for staff. Built-in roles (Admin, Support staff, Customer)
live in code (app/services/permissions.py), so nobody can lock themselves out.
"""

from typing import Any

from sqlalchemy import Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import TicketScope


class StaffRole(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "staff_roles"

    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(300), server_default="")
    ticket_scope: Mapped[TicketScope] = mapped_column(
        str_enum(TicketScope, "staff_role_ticket_scope"),
        server_default=TicketScope.TEAM.value,
    )
    # {"tickets": ["read", "update"], ...}. Checked by permissions.normalize.
    permissions: Mapped[dict[str, Any]] = mapped_column(
        server_default=text("'{}'::jsonb")
    )

    __table_args__ = (
        # Role names are unique, ignoring upper/lower case.
        Index("uq_staff_roles_name_lower", func.lower(name), unique=True),
    )
