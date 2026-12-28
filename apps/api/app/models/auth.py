"""Server-side records for login sessions and one-time links."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, str_enum
from app.models.enums import AuthTokenPurpose


class RefreshToken(CreatedAt, Base):
    """One refresh token. Its id is the token's `jti` claim.

    Every refresh revokes the old row and adds a new one in the same family.
    If a revoked token is used again, someone copied it: the whole family
    (that login session) is revoked.
    """

    __tablename__ = "refresh_tokens"

    # Not server-generated: the id goes into the JWT before the row is saved.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, sort_order=-100)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]


class AuthToken(UUIDPrimaryKey, CreatedAt, Base):
    """A one-time link: accept an invite, or reset a password.

    Only a SHA-256 hash of the token is stored. The real token exists only
    in the email, so a database leak does not give working links.
    """

    __tablename__ = "auth_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    purpose: Mapped[AuthTokenPurpose] = mapped_column(
        str_enum(AuthTokenPurpose, "auth_token_purpose")
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
