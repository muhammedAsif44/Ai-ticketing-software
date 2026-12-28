"""Conversation routes: timeline, replies and notes, files, mentions, presence."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.rate_limit import get_redis
from app.models import User
from app.models.enums import MessageVisibility, UserRole
from app.routers.deps import CurrentUserDep, DbSession, StaffDep, TicketDep, require
from app.schemas.message import AttachmentLink, MessageOut, PresenceIn, PresenceOut
from app.schemas.ticket import StaffOption
from app.services import messages as messages_service
from app.services import presence
from app.services.permissions import allows
from app.services.storage import Storage, get_storage

router = APIRouter(tags=["conversation"])

StorageDep = Annotated[Storage, Depends(get_storage)]
CanRead = Annotated[User, Depends(require("tickets", "read"))]


@router.get("/api/tickets/{ticket_id}/messages", responses={404: {}})
def list_messages(ticket: TicketDep, user: CanRead, db: DbSession) -> list[MessageOut]:
    """Replies, and internal notes for staff who may read them. Oldest first."""
    return messages_service.list_messages(db, user, ticket)


@router.post(
    "/api/tickets/{ticket_id}/messages",
    status_code=status.HTTP_201_CREATED,
    responses={400: {}, 403: {}, 404: {}, 413: {}},
)
def add_message(
    ticket: TicketDep,
    user: CurrentUserDep,
    db: DbSession,
    storage: StorageDep,
    body: Annotated[str, Form(max_length=20000)],
    visibility: Annotated[MessageVisibility, Form()] = MessageVisibility.PUBLIC,
    mention_ids: Annotated[list[uuid.UUID] | None, Form()] = None,
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> MessageOut:
    """Post a reply (PUBLIC) or an internal note (INTERNAL, staff only), with files."""
    internal = visibility == MessageVisibility.INTERNAL
    allowed = (
        user.role != UserRole.CUSTOMER and allows(user, "internal_notes", "create")
        if internal
        else allows(user, "tickets", "create")
    )
    if not allowed:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "You do not have permission to do this."
        )
    message = messages_service.add_message(
        db,
        storage,
        user,
        ticket,
        body=body,
        visibility=visibility,
        mention_ids=mention_ids or [],
        files=[(f.filename or "file", f.file) for f in files or []],
    )
    db.commit()
    return messages_service.message_out(user, message)


@router.get("/api/attachments/{attachment_id}/link", responses={404: {}})
def get_attachment_link(
    attachment_id: uuid.UUID, user: CanRead, db: DbSession, storage: StorageDep
) -> AttachmentLink:
    """A download link that works for a minute."""
    return messages_service.attachment_link(db, storage, user, attachment_id)


@router.get("/api/tickets/{ticket_id}/mentionable", responses={403: {}, 404: {}})
def list_mentionable(
    ticket: TicketDep, user: StaffDep, db: DbSession
) -> list[StaffOption]:
    """Staff who can be @mentioned on this ticket."""
    return messages_service.mentionable(db, ticket)


@router.post("/api/tickets/{ticket_id}/presence", responses={403: {}, 404: {}})
def heartbeat(ticket: TicketDep, data: PresenceIn, user: StaffDep) -> list[PresenceOut]:
    """I am here (viewing or replying). Returns the other staff here now."""
    return presence.beat(get_redis(), ticket.id, user, data.state)


@router.delete(
    "/api/tickets/{ticket_id}/presence",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={403: {}, 404: {}},
)
def leave_ticket(ticket: TicketDep, user: StaffDep) -> None:
    presence.leave(get_redis(), ticket.id, user)
