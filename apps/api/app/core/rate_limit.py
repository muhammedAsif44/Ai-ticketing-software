"""Count failed attempts in Redis, so limits hold across many API processes."""

import logging
from functools import lru_cache
from typing import cast

import redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_redis() -> redis.Redis:
    # The redis package has incomplete type hints for from_url and pipeline.
    return redis.Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        get_settings().redis_url, socket_timeout=2, socket_connect_timeout=2
    )


class RateLimiter:
    """Fixed window: at most `limit` hits per key in `window_seconds`.

    If Redis is down, requests are allowed (and an error is logged) so that
    nobody is locked out of the app because of a cache outage.
    """

    def __init__(self, client: redis.Redis, prefix: str) -> None:
        self.client = client
        self.prefix = prefix

    def _key(self, key: str) -> str:
        return f"ratelimit:{self.prefix}:{key}"

    def seconds_blocked(self, key: str, limit: int) -> int:
        """0 if allowed, otherwise how many seconds until the window ends."""
        try:
            count = cast(bytes | None, self.client.get(self._key(key)))
            if count is None or int(count) < limit:
                return 0
            ttl = self.client.ttl(self._key(key))
            return max(ttl, 1)
        except redis.RedisError:
            logger.exception("Rate limiter unavailable; allowing request")
            return 0

    def take(self, key: str, limit: int, window_seconds: int) -> int:
        """Count one use. 0 if within the limit, otherwise seconds to wait.

        Counting and checking are one step, so requests sent at the same
        moment cannot all slip through.
        """
        try:
            pipe = self.client.pipeline()  # pyright: ignore[reportUnknownMemberType]
            pipe.incr(self._key(key))
            pipe.expire(self._key(key), window_seconds, nx=True)
            pipe.ttl(self._key(key))
            count, _, ttl = cast(list[int], pipe.execute())
        except redis.RedisError:
            logger.exception("Rate limiter unavailable; allowing request")
            return 0
        return 0 if count <= limit else max(ttl, 1)

    def hit(self, key: str, window_seconds: int) -> None:
        try:
            pipe = self.client.pipeline()  # pyright: ignore[reportUnknownMemberType]
            pipe.incr(self._key(key))
            pipe.expire(self._key(key), window_seconds, nx=True)
            pipe.execute()
        except redis.RedisError:
            logger.exception("Rate limiter unavailable; attempt not counted")

    def reset(self, key: str) -> None:
        try:
            self.client.delete(self._key(key))
        except redis.RedisError:
            logger.exception("Rate limiter unavailable; could not reset")
