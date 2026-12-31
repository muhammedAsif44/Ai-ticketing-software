"""Dependencies used by every protected route.

    user: CurrentUserDep                           any signed-in user
    user: Annotated[User, Depends(require("customers", "update"))]
                                                   403 without that right
    ticket: TicketDep                              404 unless the user may see it

CSRF is checked here too: every POST, PUT, PATCH or DELETE that uses the
session must send the X-CSRF-Token header. A route cannot forget it.
"""

import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import InvalidTokenError, TokenClaims, decode_token
from app.models import Ticket, User
from app.models.enums import UserRole
from app.services.access import can_sign_in, get_visible_ticket
from app.services.auth import SessionTokens, session_is_active
from app.services.permissions import Action, Module, allows

# App-specific names: cookies are shared by every app on the same host (all
# ports of localhost), and another app's "access_token" at path "/" would be
# sent after ours and replace it. The web app reads the CSRF name too
# (apps/web/src/lib/api/client.ts).
ACCESS_COOKIE = "ticketing_access"
REFRESH_COOKIE = "ticketing_refresh"
CSRF_COOKIE = "ticketing_csrf"
CSRF_HEADER = "X-CSRF-Token"
# The refresh token is only ever sent to /api/auth/*, never to other routes.
REFRESH_COOKIE_PATH = "/api/auth"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

DbSession = Annotated[Session, Depends(get_db)]

NOT_SIGNED_IN = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in.")


# --- Cookies ---


def _max_age(expires_at: datetime) -> int:
    return max(int((expires_at - datetime.now(expires_at.tzinfo)).total_seconds()), 0)


def set_session_cookies(response: Response, tokens: SessionTokens) -> None:
    settings = get_settings()
    secure = settings.cookie_secure
    response.set_cookie(
        ACCESS_COOKIE,
        tokens.access_token,
        max_age=_max_age(tokens.access_expires_at),
        path="/api",
        httponly=True,  # JavaScript cannot read it, so XSS cannot steal it
        secure=secure,
        samesite=settings.cookie_samesite,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=_max_age(tokens.refresh_expires_at),
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite=settings.cookie_samesite,
    )
    response.set_cookie(
        CSRF_COOKIE,
        tokens.csrf_token,
        max_age=_max_age(tokens.refresh_expires_at),
        path="/",
        httponly=False,  # the web app reads it and sends it back as a header
        secure=secure,
        samesite=settings.cookie_samesite,
    )


def clear_session_cookies(response: Response) -> None:
    settings = get_settings()
    # Same flags as when set, or a browser in a frame may keep the old cookie.
    secure, samesite = settings.cookie_secure, settings.cookie_samesite
    for name, path, httponly in (
        (ACCESS_COOKIE, "/api", True),
        (REFRESH_COOKIE, REFRESH_COOKIE_PATH, True),
        (CSRF_COOKIE, "/", False),
    ):
        response.delete_cookie(
            name, path=path, secure=secure, httponly=httponly, samesite=samesite
        )


def check_csrf(request: Request, claims: TokenClaims) -> None:
    if request.method in SAFE_METHODS:
        return
    sent = request.headers.get(CSRF_HEADER, "")
    if not secrets.compare_digest(sent, claims.csrf):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF check failed.")


# --- Current user ---


@dataclass(frozen=True)
class AuthContext:
    user: User
    claims: TokenClaims


def current_auth(request: Request, db: DbSession) -> AuthContext:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise NOT_SIGNED_IN
    try:
        claims = decode_token(token, "access")
    except InvalidTokenError:
        raise NOT_SIGNED_IN from None
    user = db.get(User, claims.user_id)
    if user is None or not can_sign_in(db, user):
        raise NOT_SIGNED_IN
    # Logged out, or session ended after a password reset: refuse at once.
    if not session_is_active(db, claims.session_id):
        raise NOT_SIGNED_IN
    check_csrf(request, claims)
    request.state.user_id = str(user.id)  # for the request log
    return AuthContext(user=user, claims=claims)


def current_user(auth: Annotated[AuthContext, Depends(current_auth)]) -> User:
    return auth.user


CurrentUserDep = Annotated[User, Depends(current_user)]


def require_role(*roles: UserRole) -> Callable[[User], User]:
    """Only these roles may call the route. Others get 403."""

    def dependency(user: CurrentUserDep) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed.")
        return user

    return dependency


def require(module: Module, action: Action) -> Callable[[User], User]:
    """Only people whose role gives this right may call the route (else 403).

    Rights are what someone may do; which rows they see is still checked by
    app/services/access.py inside the services.
    """

    def dependency(user: CurrentUserDep) -> User:
        if not allows(user, module, action):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "You do not have permission to do this."
            )
        return user

    return dependency


def require_ticket_access(
    ticket_id: uuid.UUID, user: CurrentUserDep, db: DbSession
) -> Ticket:
    """The ticket from the URL, if this user may see it.

    404 (not 403) when they may not, so nobody can find out which ticket
    ids exist in other companies.
    """
    if not allows(user, "tickets", "read"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "You do not have permission to do this."
        )
    ticket = get_visible_ticket(db, user, ticket_id)
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found.")
    return ticket


TicketDep = Annotated[Ticket, Depends(require_ticket_access)]


def require_staff(user: CurrentUserDep) -> User:
    """Admins and agents only. Customers get 403."""
    if user.role == UserRole.CUSTOMER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only staff can do this.")
    return user


StaffDep = Annotated[User, Depends(require_staff)]
