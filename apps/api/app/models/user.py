from datetime import datetime

from sqlalchemy import Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey, str_enum
from app.models.enums import UserRole


class User(UUIDPrimaryKey, Timestamps, Base):
    """Everyone who can sign in: admins, agents and customer contacts."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320))
    full_name: Mapped[str] = mapped_column(String(200))
    # Empty until the user accepts an invite and sets a password.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(str_enum(UserRole, "user_role"))
    # Users are never deleted, only disabled, so history stays intact.
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    last_login_at: Mapped[datetime | None]

    __table_args__ = (
        # One account per email, ignoring upper/lower case.
        Index("uq_users_email_lower", func.lower(email), unique=True),
    )
