"""How often one signed-in person may do things that send email or use storage.

@router.post("", dependencies=[Depends(limit_tickets)])
"""

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.rate_limit import RateLimiter, get_redis
from app.models import User
from app.routers.deps import CurrentUserDep


def _take(user: User, name: str, limit: int, window_seconds: int) -> None:
    wait = RateLimiter(get_redis(), name).take(str(user.id), limit, window_seconds)
    if wait:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "You are doing that too often. Try again later.",
            headers={"Retry-After": str(wait)},
        )


def limit_tickets(user: CurrentUserDep) -> None:
    _take(user, "tickets", get_settings().tickets_per_hour, 60 * 60)


def limit_replies(user: CurrentUserDep) -> None:
    _take(user, "replies", get_settings().replies_per_10_minutes, 10 * 60)


def limit_invites(user: CurrentUserDep) -> None:
    _take(user, "invites", get_settings().invites_per_hour, 60 * 60)
