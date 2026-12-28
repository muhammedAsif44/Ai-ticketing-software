"""Password hashing and signed tokens. No database access here."""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

ALGORITHM = "HS256"
TokenType = Literal["access", "refresh"]

# Argon2 with pwdlib's recommended settings.
_password_hash = PasswordHash.recommended()
# Used when the email is unknown, so a wrong email takes as long as a wrong
# password. Otherwise response time would reveal which emails exist.
_DUMMY_HASH = _password_hash.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(
    password: str, password_hash: str | None
) -> tuple[bool, str | None]:
    """Check a password. Returns (ok, new_hash).

    new_hash is set when the stored hash uses old settings and should be
    replaced. Always does the full Argon2 work, even with no stored hash.
    """
    if password_hash is None:
        _password_hash.verify(password, _DUMMY_HASH)
        return False, None
    return _password_hash.verify_and_update(password, password_hash)


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def new_one_time_token() -> tuple[str, str]:
    """A token for an email link. Returns (token for the email, hash to store)."""
    token = secrets.token_urlsafe(32)
    return token, hash_one_time_token(token)


def hash_one_time_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True)
class TokenClaims:
    user_id: uuid.UUID
    token_type: TokenType
    jti: uuid.UUID
    # The login session (refresh token family). Logout revokes it, which also
    # makes every access token of that session stop working at once.
    session_id: uuid.UUID
    csrf: str
    expires_at: datetime


def create_token(
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    token_type: TokenType,
    csrf: str,
    lifetime: timedelta,
    jti: uuid.UUID | None = None,
    now: datetime | None = None,
) -> tuple[str, TokenClaims]:
    issued_at = now or datetime.now(UTC)
    claims = TokenClaims(
        user_id=user_id,
        token_type=token_type,
        jti=jti or uuid.uuid4(),
        session_id=session_id,
        csrf=csrf,
        expires_at=issued_at + lifetime,
    )
    payload = {
        "sub": str(claims.user_id),
        "type": claims.token_type,
        "jti": str(claims.jti),
        "sid": str(claims.session_id),
        "csrf": claims.csrf,
        "iat": issued_at,
        "exp": claims.expires_at,
    }
    # PyJWT's optional crypto-key types are incomplete; HS256 uses a plain string.
    token = jwt.encode(  # pyright: ignore[reportUnknownMemberType]
        payload, get_settings().jwt_secret, algorithm=ALGORITHM
    )
    return token, claims


class InvalidTokenError(Exception):
    pass


def decode_token(token: str, expected_type: TokenType) -> TokenClaims:
    """Verify signature, expiry and type. Raises InvalidTokenError."""
    try:
        payload = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
            token,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],  # never accept "none" or another algorithm
            options={"require": ["sub", "type", "jti", "sid", "csrf", "exp", "iat"]},
        )
        claims = TokenClaims(
            user_id=uuid.UUID(payload["sub"]),
            token_type=payload["type"],
            jti=uuid.UUID(payload["jti"]),
            session_id=uuid.UUID(payload["sid"]),
            csrf=str(payload["csrf"]),
            expires_at=datetime.fromtimestamp(payload["exp"], UTC),
        )
    except (jwt.PyJWTError, ValueError, KeyError, TypeError) as error:
        raise InvalidTokenError(str(error)) from error
    if claims.token_type != expected_type:
        raise InvalidTokenError("wrong token type")
    return claims
