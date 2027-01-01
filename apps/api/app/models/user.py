import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import UserRole
from app.models.role import StaffRole


class User(UUIDPrimaryKey, Timestamps, Base):
    """Everyone who can sign in: admins, agents and customer contacts."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320))
    full_name: Mapped[str] = mapped_column(String(200))
    # Empty until the user accepts an invite and sets a password.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(str_enum(UserRole, "user_role"))
    # Only for AGENT accounts. Empty means the built-in "Support staff" role.
    # RESTRICT: a role cannot be deleted while someone has it.
    staff_role_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("staff_roles.id", ondelete="RESTRICT"), index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), index=True
    )
    # Users are never deleted, only disabled, so history stays intact.
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    last_login_at: Mapped[datetime | None]

    # Loaded together with the user: every permission check needs it.
    staff_role: Mapped[StaffRole | None] = relationship(lazy="joined")

    __table_args__ = (
        # One account per email, ignoring upper/lower case.
        Index("uq_users_email_lower", func.lower(email), unique=True),
        CheckConstraint(
            "role = 'AGENT' OR staff_role_id IS NULL",
            name="staff_role_only_for_agents",
        ),
    )
