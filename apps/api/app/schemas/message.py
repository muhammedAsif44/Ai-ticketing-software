import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.models.enums import MessageVisibility
from app.schemas.ticket import PersonRef

Body = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)
]


class AttachmentOut(BaseModel):
    id: uuid.UUID
    file_name: str
    content_type: str
    size_bytes: int


class MessageOut(BaseModel):
    id: uuid.UUID
    visibility: MessageVisibility
    body: str
    author: PersonRef
    # True when staff wrote it, False for the customer.
    from_staff: bool
    attachments: list[AttachmentOut]
    mentions: list[PersonRef]
    created_at: datetime


class AttachmentLink(BaseModel):
    """A download link that stops working at expires_at."""

    url: str
    expires_at: datetime


class SavedReplyIn(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    body: Body
    # False: only you see it. True: all staff see it.
    is_shared: bool = False


class SavedReplyOut(BaseModel):
    id: uuid.UUID
    title: str
    body: str
    is_shared: bool
    author: PersonRef
    # You may edit or delete it (your own, or you are an admin).
    can_edit: bool


PresenceState = Literal["viewing", "replying"]


class PresenceIn(BaseModel):
    state: PresenceState


class PresenceOut(BaseModel):
    user: PersonRef
    state: PresenceState
