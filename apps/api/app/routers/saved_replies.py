import uuid

from fastapi import APIRouter, status

from app.routers.deps import DbSession, StaffDep
from app.schemas.message import SavedReplyIn, SavedReplyOut
from app.services import saved_replies as service

router = APIRouter(prefix="/api/saved-replies", tags=["conversation"])


@router.get("")
def list_saved_replies(
    user: StaffDep, db: DbSession, search: str | None = None
) -> list[SavedReplyOut]:
    """Your saved replies and the shared ones."""
    return service.list_replies(db, user, search)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_saved_reply(
    data: SavedReplyIn, user: StaffDep, db: DbSession
) -> SavedReplyOut:
    reply = service.create_reply(db, user, data)
    db.commit()
    return service.reply_out(user, reply)


@router.put("/{reply_id}", responses={400: {}, 404: {}})
def update_saved_reply(
    reply_id: uuid.UUID, data: SavedReplyIn, user: StaffDep, db: DbSession
) -> SavedReplyOut:
    reply = service.update_reply(db, user, reply_id, data)
    db.commit()
    return service.reply_out(user, reply)


@router.delete(
    "/{reply_id}", status_code=status.HTTP_204_NO_CONTENT, responses={400: {}, 404: {}}
)
def delete_saved_reply(reply_id: uuid.UUID, user: StaffDep, db: DbSession) -> None:
    service.delete_reply(db, user, reply_id)
    db.commit()
