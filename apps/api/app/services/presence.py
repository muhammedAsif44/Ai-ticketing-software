"""Who else is looking at, or replying to, a ticket right now.

Each open ticket page sends a heartbeat every few seconds. A heartbeat is a
Redis key that expires by itself, so a closed tab disappears within TTL
seconds. If Redis is down the warning is simply not shown.
"""

import json
import logging
import uuid
from typing import cast

import redis

from app.models import User
from app.schemas.message import PresenceOut, PresenceState
from app.schemas.ticket import PersonRef

logger = logging.getLogger(__name__)

TTL_SECONDS = 30


def _members_key(ticket_id: uuid.UUID) -> str:
    return f"presence:{ticket_id}"


def _person_key(ticket_id: uuid.UUID, user_id: str) -> str:
    return f"presence:{ticket_id}:{user_id}"


def beat(
    client: redis.Redis, ticket_id: uuid.UUID, user: User, state: PresenceState
) -> list[PresenceOut]:
    """Record this person and return everybody else on the ticket."""
    me = str(user.id)
    value = json.dumps({"name": user.full_name, "state": state})
    try:
        client.set(_person_key(ticket_id, me), value, ex=TTL_SECONDS)
        client.sadd(_members_key(ticket_id), me)
        client.expire(_members_key(ticket_id), TTL_SECONDS * 4)
        members = cast(set[bytes], client.smembers(_members_key(ticket_id)))
        others = sorted(m.decode() for m in members if m.decode() != me)
        if not others:
            return []
        keys = [_person_key(ticket_id, uid) for uid in others]
        values = cast(list[bytes | None], client.mget(keys))
    except redis.RedisError:
        logger.exception("Presence heartbeat failed")
        return []
    present: list[PresenceOut] = []
    gone: list[str] = []
    for uid, raw in zip(others, values, strict=True):
        if raw is None:
            gone.append(uid)
            continue
        data = json.loads(raw)
        present.append(
            PresenceOut(
                user=PersonRef(id=uuid.UUID(uid), full_name=data["name"]),
                state=data["state"],
            )
        )
    if gone:
        try:
            client.srem(_members_key(ticket_id), *gone)
        except redis.RedisError:
            logger.exception("Presence clean-up failed")
    return sorted(present, key=lambda p: p.user.full_name)


def leave(client: redis.Redis, ticket_id: uuid.UUID, user: User) -> None:
    try:
        client.delete(_person_key(ticket_id, str(user.id)))
        client.srem(_members_key(ticket_id), str(user.id))
    except redis.RedisError:
        logger.exception("Presence leave failed")
