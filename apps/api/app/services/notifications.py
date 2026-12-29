"""Reading and clearing a person's in-app notifications."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.models.conversation import Notification
from app.models.user import User
from app.schemas.notification import NotificationList, NotificationOut
from app.services.errors import NotFoundError


def list_for(db: Session, user: User, limit: int) -> NotificationList:
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
    )
    unread = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return NotificationList(
        items=[NotificationOut.model_validate(row) for row in rows], unread=unread or 0
    )


def mark_read(db: Session, user: User, notification_id: uuid.UUID) -> None:
    row = db.get(Notification, notification_id)
    if row is None or row.user_id != user.id:  # someone else's: not found
        raise NotFoundError("Notification not found.")
    if row.read_at is None:
        row.read_at = clock.utcnow()
    db.flush()


def mark_all_read(db: Session, user: User) -> None:
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=clock.utcnow())
    )
