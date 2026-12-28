"""Saved replies: answers staff reuse. Your own, plus the shared ones."""

import uuid

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models import SavedReply, User
from app.models.enums import UserRole
from app.schemas.message import SavedReplyIn, SavedReplyOut
from app.schemas.ticket import PersonRef
from app.services.errors import NotFoundError, RuleError


def _visible(user: User) -> Select[tuple[SavedReply]]:
    return select(SavedReply).where(
        or_(SavedReply.created_by_id == user.id, SavedReply.is_shared)
    )


def _can_edit(user: User, reply: SavedReply) -> bool:
    return reply.created_by_id == user.id or user.role == UserRole.ADMIN


def reply_out(user: User, reply: SavedReply) -> SavedReplyOut:
    return SavedReplyOut(
        id=reply.id,
        title=reply.title,
        body=reply.body,
        is_shared=reply.is_shared,
        author=PersonRef(id=reply.created_by.id, full_name=reply.created_by.full_name),
        can_edit=_can_edit(user, reply),
    )


def list_replies(db: Session, user: User, search: str | None) -> list[SavedReplyOut]:
    query = _visible(user).order_by(func.lower(SavedReply.title), SavedReply.id)
    if search and search.strip():
        query = query.where(SavedReply.title.ilike(f"%{search.strip()}%"))
    return [reply_out(user, r) for r in db.scalars(query).unique()]


def create_reply(db: Session, user: User, data: SavedReplyIn) -> SavedReply:
    reply = SavedReply(
        title=data.title, body=data.body, is_shared=data.is_shared, created_by=user
    )
    db.add(reply)
    db.flush()
    return reply


def _editable(db: Session, user: User, reply_id: uuid.UUID) -> SavedReply:
    reply = db.scalar(_visible(user).where(SavedReply.id == reply_id))
    if reply is None:
        raise NotFoundError("Saved reply not found.")
    if not _can_edit(user, reply):
        raise RuleError("Only the person who wrote it, or an admin, can change it.")
    return reply


def update_reply(
    db: Session, user: User, reply_id: uuid.UUID, data: SavedReplyIn
) -> SavedReply:
    reply = _editable(db, user, reply_id)
    reply.title, reply.body, reply.is_shared = data.title, data.body, data.is_shared
    db.flush()
    return reply


def delete_reply(db: Session, user: User, reply_id: uuid.UUID) -> None:
    db.delete(_editable(db, user, reply_id))
    db.flush()
