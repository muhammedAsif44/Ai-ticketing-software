"""Replies, internal notes, their files and @mentions. No HTTP code here.

Privacy rule: a customer never gets an internal note, or a file of one,
from any function here. Staff need the "see internal notes" right too.
"""

import re
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import BinaryIO

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.models import Attachment, Message, ProjectMember, Ticket, User
from app.models.enums import MessageVisibility, TicketStatus, UserRole
from app.schemas.message import AttachmentLink, AttachmentOut, MessageOut
from app.schemas.ticket import PersonRef, StaffOption
from app.services import file_types, notify, permissions
from app.services import tickets as tickets_service
from app.services.access import get_visible_ticket
from app.services.errors import NotFoundError, RuleError, TooLargeError
from app.services.storage import Storage

PUBLIC = MessageVisibility.PUBLIC
MAX_MENTIONS = 20


def may_post(user: User, visibility: MessageVisibility) -> bool:
    """Replies need the right to raise tickets; notes are staff only."""
    if visibility == MessageVisibility.INTERNAL:
        return user.role != UserRole.CUSTOMER and permissions.allows(
            user, "internal_notes", "create"
        )
    return permissions.allows(user, "tickets", "create")


def can_see_project(db: Session, user: User, project_id: uuid.UUID) -> bool:
    """Active staff who can open this project's tickets."""
    if not user.is_active or user.role == UserRole.CUSTOMER:
        return False
    if not permissions.allows(user, "tickets", "read"):
        return False
    if permissions.sees_every_project(user):
        return True
    return db.get(ProjectMember, (project_id, user.id)) is not None


def _person(user: User) -> PersonRef:
    return PersonRef(id=user.id, full_name=user.full_name)


def message_out(viewer: User, message: Message) -> MessageOut:
    staff_viewer = viewer.role != UserRole.CUSTOMER
    return MessageOut(
        id=message.id,
        visibility=message.visibility,
        body=message.body,
        author=_person(message.author),
        from_staff=message.author.role != UserRole.CUSTOMER,
        attachments=[
            AttachmentOut(
                id=a.id,
                file_name=a.file_name,
                content_type=a.content_type,
                size_bytes=a.size_bytes,
            )
            for a in message.attachments
        ],
        mentions=[_person(u) for u in message.mentions] if staff_viewer else [],
        created_at=message.created_at,
    )


def list_messages(db: Session, viewer: User, ticket: Ticket) -> list[MessageOut]:
    """The timeline, oldest first. Notes only for staff who may read them."""
    query = (
        select(Message)
        .where(Message.ticket_id == ticket.id)
        .order_by(Message.created_at, Message.id)
    )
    if not permissions.reads_notes(viewer):
        query = query.where(Message.visibility == PUBLIC)
    return [message_out(viewer, m) for m in db.scalars(query).unique()]


# --- Writing ---


@dataclass(frozen=True)
class CheckedFile:
    name: str
    content_type: str
    data: bytes


def _safe_name(raw: str) -> str:
    # Keep only the last part of a path, without control characters.
    name = re.split(r"[\\/]", raw)[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    return name[-255:] or "file"


def _check_file(raw_name: str, stream: BinaryIO, max_bytes: int) -> CheckedFile:
    name = _safe_name(raw_name)
    # Read one byte more than allowed: enough to know it is too big.
    data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        limit = max_bytes / (1024 * 1024)
        raise TooLargeError(f"{name} is larger than {limit:g} MB.")
    if not data:
        raise RuleError(f"{name} is empty.")
    kind = file_types.sniff(name, data)
    if kind is None:
        raise RuleError(
            f"{name}: this file type is not allowed. {file_types.ALLOWED_HINT}"
        )
    return CheckedFile(name=name, content_type=kind, data=data)


def _mentioned(
    db: Session,
    ticket: Ticket,
    ids: list[uuid.UUID],
    visibility: MessageVisibility,
) -> list[User]:
    wanted = list(dict.fromkeys(ids))
    if len(wanted) > MAX_MENTIONS:
        raise RuleError(f"Mention at most {MAX_MENTIONS} people.")
    if not wanted:
        return []
    found = {u.id: u for u in db.scalars(select(User).where(User.id.in_(wanted)))}
    people: list[User] = []
    for user_id in wanted:
        user = found.get(user_id)
        if user is None or not can_see_project(db, user, ticket.project_id):
            raise RuleError("You can only mention staff who work on this project.")
        if visibility != PUBLIC and not permissions.reads_notes(user):
            raise RuleError(
                f"{user.full_name} cannot see internal notes. "
                "Remove the mention or ask an admin to change their role."
            )
        people.append(user)
    return people


def add_message(
    db: Session,
    storage: Storage,
    author: User,
    ticket: Ticket,
    *,
    body: str,
    visibility: MessageVisibility,
    mention_ids: list[uuid.UUID],
    files: list[tuple[str, BinaryIO]],
) -> Message:
    """Add a reply or note with its files. Checks every file before storing any."""
    text = body.strip()
    if not text:
        raise RuleError("Write a message first.")
    if len(text) > 20000:
        raise RuleError("A message can be at most 20,000 characters.")
    if ticket.merged_into_id is not None:
        raise RuleError("This ticket was merged. Reply on the ticket it went into.")
    settings = get_settings()
    if len(files) > settings.attachment_max_files:
        raise RuleError(
            f"Attach at most {settings.attachment_max_files} files at once."
        )
    checked = [
        _check_file(name, stream, settings.attachment_max_bytes)
        for name, stream in files
    ]
    customer = author.role == UserRole.CUSTOMER
    message = Message(
        ticket_id=ticket.id, author=author, visibility=visibility, body=text
    )
    message.mentions = (
        [] if customer else _mentioned(db, ticket, mention_ids, visibility)
    )
    db.add(message)
    db.flush()
    for file in checked:
        key = f"tickets/{ticket.id}/{uuid.uuid4()}"
        storage.put(key, file.data, file.content_type)
        db.add(
            Attachment(
                ticket_id=ticket.id,
                message_id=message.id,
                uploaded_by_id=author.id,
                file_name=file.name,
                content_type=file.content_type,
                size_bytes=len(file.data),
                storage_key=key,
            )
        )
    ticket.updated_at = clock.utcnow()
    db.flush()
    # The customer answered: the ticket is ours to work on again.
    if (
        customer
        and visibility == PUBLIC
        and ticket.status == TicketStatus.WAITING_CUSTOMER
    ):
        tickets_service.change_status(db, author, ticket, TicketStatus.IN_PROGRESS)
    notify.message_added(db, ticket, message, author, list(message.mentions))
    db.refresh(message, ["attachments"])
    return message


def attachment_link(
    db: Session, storage: Storage, viewer: User, attachment_id: uuid.UUID
) -> AttachmentLink:
    """A short-lived download link, after checking the viewer may see the file.

    404 for a file the viewer may not see, so its existence is not revealed.
    """
    missing = NotFoundError("File not found.")
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise missing
    if get_visible_ticket(db, viewer, attachment.ticket_id) is None:
        raise missing
    message = (
        None
        if attachment.message_id is None
        else db.get(Message, attachment.message_id)
    )
    # A file without its message is treated like a note: staff only.
    public = message is not None and message.visibility == PUBLIC
    if not public and not permissions.reads_notes(viewer):
        raise missing
    seconds = get_settings().attachment_link_seconds
    url = storage.download_url(
        attachment.storage_key, attachment.file_name, attachment.content_type, seconds
    )
    return AttachmentLink(
        url=url, expires_at=clock.utcnow() + timedelta(seconds=seconds)
    )


def mentionable(db: Session, ticket: Ticket) -> list[StaffOption]:
    staff = db.scalars(
        select(User)
        .where(User.is_active, User.role != UserRole.CUSTOMER)
        .order_by(func.lower(User.full_name), User.id)
    )
    return [
        StaffOption(
            id=u.id, full_name=u.full_name, role_label=permissions.role_label(u)
        )
        for u in staff
        if can_see_project(db, u, ticket.project_id)
    ]
