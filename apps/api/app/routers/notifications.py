import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.routers.deps import CurrentUserDep, DbSession
from app.schemas.notification import NotificationList
from app.services import notifications as notifications_service

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    user: CurrentUserDep,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> NotificationList:
    """Your latest notifications, newest first, and how many are unread."""
    return notifications_service.list_for(db, user, limit)


@router.post("/read-all", status_code=204)
def mark_all_notifications_read(user: CurrentUserDep, db: DbSession) -> None:
    notifications_service.mark_all_read(db, user)
    db.commit()


@router.post("/{notification_id}/read", status_code=204, responses={404: {}})
def mark_notification_read(
    notification_id: uuid.UUID, user: CurrentUserDep, db: DbSession
) -> None:
    notifications_service.mark_read(db, user, notification_id)
    db.commit()
