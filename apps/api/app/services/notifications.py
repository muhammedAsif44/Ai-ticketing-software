"""Reading and clearing a person's in-app notifications."""

import uuid

from sqlalchemy import ColumnElement, false, func, or_, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.models.conversation import Notification
from app.models.enums import UserRole
from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.notification import NotificationList, NotificationOut
from app.services import permissions
from app.services.access import visible_tickets
from app.services.errors import NotFoundError
from app.services.notify import NOTE_KINDS


def _readable(user: User) -> list[ColumnElement[bool]]:
    """This person's notifications that they may still read. Their access can
    change after a notification was written, so it is checked again here."""
    if permissions.allows(user, "tickets", "read"):
        tickets = visible_tickets(user).with_only_columns(Ticket.id)
        about = Notification.ticket_id.in_(tickets)
    else:
        about = false()
    rules = [
        Notification.user_id == user.id,
        or_(Notification.ticket_id.is_(None), about),
    ]
    if not permissions.reads_notes(user):
        rules.append(Notification.kind.not_in(NOTE_KINDS))
    if user.role == UserRole.CUSTOMER:  # only staff are ever mentioned
        rules.append(Notification.kind != "message.mention")
    return rules


def list_for(db: Session, user: User, limit: int) -> NotificationList:
    rows = db.scalars(
        select(Notification)
        .where(*_readable(user))
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
    )
    unread = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(*_readable(user), Notification.read_at.is_(None))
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
