import secrets
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.email import send_email
from app.core.rate_limit import RateLimiter, get_redis
from app.core.security import InvalidTokenError
from app.models import User
from app.routers.deps import (
    CSRF_HEADER,
    REFRESH_COOKIE,
    CurrentUserDep,
    DbSession,
    clear_session_cookies,
    set_session_cookies,
)
from app.schemas.auth import (
    CurrentUser,
    InviteAccept,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
)
from app.services import auth as auth_service
from app.services import users as users_service

router = APIRouter(prefix="/api/auth", tags=["auth"])

WRONG_LOGIN = "Email or password is wrong."
# Per IP, a little more room: offices share one IP address.
IP_LIMIT_FACTOR = 4
RESET_LIMIT = 3


def get_login_limiter() -> RateLimiter:
    return RateLimiter(get_redis(), "login")


def get_reset_limiter() -> RateLimiter:
    return RateLimiter(get_redis(), "password-reset")


def _client_ip(request: Request) -> str:
    # Behind a reverse proxy, run uvicorn with --proxy-headers so this is the
    # real client address, not the proxy's.
    return request.client.host if request.client else "unknown"


def _current_user_out(db: DbSession, user: User) -> CurrentUser:
    return users_service.current_user_out(db, user)


@router.post("/login", responses={401: {}, 429: {}})
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    limiter: Annotated[RateLimiter, Depends(get_login_limiter)],
) -> CurrentUser:
    settings = get_settings()
    ip = _client_ip(request)
    email_key = f"{data.email.lower()}|{ip}"
    ip_key = f"ip|{ip}"
    wait = max(
        limiter.seconds_blocked(email_key, settings.login_max_attempts),
        limiter.seconds_blocked(ip_key, settings.login_max_attempts * IP_LIMIT_FACTOR),
    )
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )

    user = auth_service.authenticate(db, data.email, data.password)
    if user is None:
        limiter.hit(email_key, settings.login_window_seconds)
        limiter.hit(ip_key, settings.login_window_seconds)
        # Same message for unknown email, wrong password and disabled user.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, WRONG_LOGIN)

    limiter.reset(email_key)
    tokens = auth_service.start_session(db, user)
    db.commit()
    set_session_cookies(response, tokens)
    return _current_user_out(db, user)


# response_model is set by hand because the function may also return a
# JSONResponse (the 401 that clears cookies).
@router.post("/refresh", response_model=CurrentUser, responses={401: {}, 403: {}})
def refresh(
    request: Request, response: Response, db: DbSession
) -> CurrentUser | JSONResponse:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in.")
    try:
        claims = auth_service.decode_refresh_token(token)
        if not secrets.compare_digest(
            request.headers.get(CSRF_HEADER, ""), claims.csrf
        ):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF check failed.")
        tokens = auth_service.rotate_session(db, claims)
    except InvalidTokenError:
        db.commit()  # keep "session ended" if a stolen token was detected
        # Return (not raise) so the cookie-clearing headers reach the browser.
        failed = JSONResponse(
            {"detail": "Session expired. Please sign in again."},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
        clear_session_cookies(failed)
        return failed
    db.commit()
    set_session_cookies(response, tokens)
    user = db.get(User, claims.user_id)
    assert user is not None  # rotate_session checked it
    return _current_user_out(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, responses={403: {}})
def logout(request: Request, response: Response, db: DbSession) -> None:
    token = request.cookies.get(REFRESH_COOKIE)
    if token:
        try:
            claims = auth_service.decode_refresh_token(token)
        except InvalidTokenError:
            claims = None  # expired or broken: nothing to end, just clear cookies
        if claims is not None:
            if not secrets.compare_digest(
                request.headers.get(CSRF_HEADER, ""), claims.csrf
            ):
                raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF check failed.")
            auth_service.end_session(db, claims.session_id)
            db.commit()
    clear_session_cookies(response)


@router.get("/me")
def me(user: CurrentUserDep, db: DbSession) -> CurrentUser:
    return _current_user_out(db, user)


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def password_reset_request(
    data: PasswordResetRequest,
    request: Request,
    db: DbSession,
    background: BackgroundTasks,
    limiter: Annotated[RateLimiter, Depends(get_reset_limiter)],
) -> dict[str, str]:
    # Always the same answer, so nobody can test which emails have accounts.
    answer = {"detail": "If the email is registered, a reset link is on its way."}
    ip = _client_ip(request)
    # One computer cannot send reset emails to many different people.
    per_ip = get_settings().resets_per_ip_per_hour
    if limiter.take(f"ip|{ip}", per_ip, 60 * 60):
        return answer
    key = f"{data.email.lower()}|{ip}"
    if limiter.seconds_blocked(key, RESET_LIMIT):
        return answer
    limiter.hit(key, 60 * 60)
    result = auth_service.request_password_reset(db, data.email)
    if result is not None:
        user, token = result
        db.commit()
        subject, body = auth_service.password_reset_email(user, token)
        background.add_task(send_email, user.email, subject, body)
    return answer


@router.post(
    "/password-reset/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={400: {}},
)
def password_reset_confirm(data: PasswordResetConfirm, db: DbSession) -> None:
    try:
        auth_service.reset_password(db, data.token, data.new_password)
    except auth_service.AuthError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    db.commit()


@router.post(
    "/invite/accept", status_code=status.HTTP_204_NO_CONTENT, responses={400: {}}
)
def invite_accept(data: InviteAccept, db: DbSession) -> None:
    try:
        auth_service.accept_invite(db, data.token, data.password)
    except auth_service.AuthError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    db.commit()
