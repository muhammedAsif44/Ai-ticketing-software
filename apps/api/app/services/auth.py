"""Login sessions, password reset and invites. No HTTP code here."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    InvalidTokenError,
    TokenClaims,
    create_token,
    decode_token,
    hash_one_time_token,
    hash_password,
    new_csrf_token,
    new_one_time_token,
    verify_password,
)
from app.models import AuthToken, Department, Location, RefreshToken, User
from app.models.enums import AuthTokenPurpose, UserRole
from app.schemas.auth import InviteRequest
from app.schemas.user import UserUpdate
from app.services import directory
from app.services.errors import ConflictError
from app.services.unique import unique_or_raise

# Two browser tabs may refresh at the same moment with the same token. The
# second one is refused, but within this window it is not treated as theft.
REUSE_GRACE = timedelta(seconds=30)


class AuthError(Exception):
    """A rule was broken. The message is safe to show to the user."""


EMAIL_TAKEN = "A user with this email already exists."


class EmailTakenError(AuthError, ConflictError):
    def __init__(self) -> None:
        super().__init__(EMAIL_TAKEN)


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    refresh_token: str
    csrf_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime


def _now() -> datetime:
    return datetime.now(UTC)


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


# --- Login and sessions ---


def authenticate(db: Session, email: str, password: str) -> User | None:
    """The user if email and password are right and the account may sign in."""
    user = find_user_by_email(db, email)
    ok, new_hash = verify_password(password, user.password_hash if user else None)
    if user is None or not ok or not user.is_active:
        return None
    if new_hash is not None:
        user.password_hash = new_hash  # hashing settings got stronger
    user.last_login_at = _now()
    return user


def _issue_tokens(
    db: Session, user_id: uuid.UUID, session_id: uuid.UUID
) -> SessionTokens:
    settings = get_settings()
    csrf = new_csrf_token()
    refresh, refresh_claims = create_token(
        user_id=user_id,
        session_id=session_id,
        token_type="refresh",
        csrf=csrf,
        lifetime=timedelta(days=settings.refresh_token_days),
    )
    db.add(
        RefreshToken(
            id=refresh_claims.jti,
            user_id=user_id,
            family_id=session_id,
            expires_at=refresh_claims.expires_at,
        )
    )
    access, access_claims = create_token(
        user_id=user_id,
        session_id=session_id,
        token_type="access",
        csrf=csrf,
        lifetime=timedelta(minutes=settings.access_token_minutes),
    )
    return SessionTokens(
        access_token=access,
        refresh_token=refresh,
        csrf_token=csrf,
        access_expires_at=access_claims.expires_at,
        refresh_expires_at=refresh_claims.expires_at,
    )


def start_session(db: Session, user: User) -> SessionTokens:
    return _issue_tokens(db, user.id, session_id=uuid.uuid4())


def session_is_active(db: Session, session_id: uuid.UUID) -> bool:
    """True while the login session has an unrevoked, unexpired refresh token."""
    return bool(
        db.scalar(
            select(
                exists().where(
                    RefreshToken.family_id == session_id,
                    RefreshToken.revoked_at.is_(None),
                    RefreshToken.expires_at > _now(),
                )
            )
        )
    )


def end_session(db: Session, session_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == session_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def end_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def rotate_session(db: Session, claims: TokenClaims) -> SessionTokens:
    """Swap a valid refresh token for new tokens. Raises InvalidTokenError.

    `claims` must come from decode_token(..., "refresh").
    """
    # Lock the row so two requests cannot rotate the same token at once.
    row = db.get(RefreshToken, claims.jti, with_for_update=True)
    if row is None or row.user_id != claims.user_id:
        raise InvalidTokenError("unknown refresh token")
    now = _now()
    if row.revoked_at is not None:
        if now - row.revoked_at > REUSE_GRACE:
            # An old token came back: it was probably stolen. End the session.
            end_session(db, row.family_id)
        raise InvalidTokenError("refresh token already used")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        end_session(db, row.family_id)
        raise InvalidTokenError("user disabled")
    row.revoked_at = now
    return _issue_tokens(db, user.id, row.family_id)


def decode_refresh_token(token: str) -> TokenClaims:
    return decode_token(token, "refresh")


# --- One-time email links (invite, password reset) ---


def _create_one_time_token(
    db: Session, user: User, purpose: AuthTokenPurpose, lifetime: timedelta
) -> str:
    # Only the newest link works: older unused ones are cancelled.
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .values(used_at=_now())
    )
    token, token_hash = new_one_time_token()
    db.add(
        AuthToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=token_hash,
            expires_at=_now() + lifetime,
        )
    )
    return token


def _use_one_time_token(db: Session, token: str, purpose: AuthTokenPurpose) -> User:
    row = db.scalar(
        select(AuthToken)
        .where(AuthToken.token_hash == hash_one_time_token(token))
        .with_for_update()
    )
    if (
        row is None
        or row.purpose != purpose
        or row.used_at is not None
        or row.expires_at <= _now()
    ):
        raise AuthError("This link is invalid or has expired.")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise AuthError("This link is invalid or has expired.")
    row.used_at = _now()
    return user


def request_password_reset(db: Session, email: str) -> tuple[User, str] | None:
    """A reset token for an active user, or None. Callers must not reveal which."""
    user = find_user_by_email(db, email)
    if user is None or not user.is_active:
        return None
    minutes = get_settings().password_reset_minutes
    token = _create_one_time_token(
        db, user, AuthTokenPurpose.PASSWORD_RESET, timedelta(minutes=minutes)
    )
    return user, token


def reset_password(db: Session, token: str, new_password: str) -> None:
    user = _use_one_time_token(db, token, AuthTokenPurpose.PASSWORD_RESET)
    user.password_hash = hash_password(new_password)
    end_all_sessions(db, user.id)  # sign out everywhere after a reset


def create_invited_user(
    db: Session, email: str, full_name: str, role: UserRole
) -> tuple[User, str]:
    """A new user without a password, and the token for their invite link."""
    if find_user_by_email(db, email) is not None:
        raise EmailTakenError()
    user = User(email=email, full_name=full_name, role=role)
    with unique_or_raise(db, EmailTakenError()):  # also gives the user an id
        db.add(user)
    hours = get_settings().invite_token_hours
    token = _create_one_time_token(
        db, user, AuthTokenPurpose.INVITE, timedelta(hours=hours)
    )
    return user, token


def invite_user(db: Session, data: InviteRequest) -> tuple[User, str]:
    user, token = create_invited_user(db, data.email, data.full_name, data.role)
    set_placement(db, user, data)
    return user, token


def set_placement(db: Session, user: User, data: InviteRequest | UserUpdate) -> None:
    """Department and location, for the fields that were sent."""
    if "department_id" in data.model_fields_set:
        user.department_id = data.department_id
        if data.department_id is not None:
            directory.active_entry(db, Department, data.department_id)
    if "location_id" in data.model_fields_set:
        user.location_id = data.location_id
        if data.location_id is not None:
            directory.active_entry(db, Location, data.location_id)


def accept_invite(db: Session, token: str, password: str) -> None:
    user = _use_one_time_token(db, token, AuthTokenPurpose.INVITE)
    user.password_hash = hash_password(password)


# --- Email text ---


def invite_email(user: User, token: str) -> tuple[str, str]:
    settings = get_settings()
    link = f"{settings.web_base_url}/accept-invite?token={token}"
    body = (
        f"Hello {user.full_name},\n\n"
        "You have been invited to the Ticketing System.\n"
        f"Set your password here (valid for {settings.invite_token_hours} hours):\n"
        f"{link}\n"
    )
    return "You are invited to the Ticketing System", body


def password_reset_email(user: User, token: str) -> tuple[str, str]:
    settings = get_settings()
    link = f"{settings.web_base_url}/reset-password?token={token}"
    body = (
        f"Hello {user.full_name},\n\n"
        "Someone asked to reset your password. If it was you, open this link "
        f"(valid for {settings.password_reset_minutes} minutes):\n"
        f"{link}\n\n"
        "If it was not you, ignore this email. Your password stays the same.\n"
    )
    return "Reset your password", body
