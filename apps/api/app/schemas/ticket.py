import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import TicketPriority, TicketSource, TicketStatus, TicketType
from app.schemas.text import OneLine

Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    OneLine,
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)
]
TagName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Tags = Annotated[list[TagName], Field(max_length=10)]


class TicketSummary(BaseModel):
    """One row in a ticket list."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    # Read from Ticket.display_number, shown as "TKT-1001".
    number: str = Field(validation_alias="display_number")
    title: str
    status: TicketStatus
    priority: TicketPriority
    team_id: uuid.UUID | None
    due_at: datetime | None
    created_at: datetime


class PersonRef(BaseModel):
    id: uuid.UUID
    full_name: str


class TicketListItem(BaseModel):
    """One row of the ticket list."""

    id: uuid.UUID
    number: str
    title: str
    status: TicketStatus
    priority: TicketPriority
    type: TicketType
    team_name: str | None
    department_name: str | None
    requester_name: str
    owner: PersonRef | None
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime
    is_overdue: bool


class TicketCounts(BaseModel):
    """Dashboard numbers. Only tickets this person may see are counted."""

    open: int
    unassigned: int
    overdue: int
    resolved_this_week: int
    # Open tickets I own or help on. For a requester: their open tickets.
    mine: int


class StaffOption(PersonRef):
    role_label: str


class NamedRef(BaseModel):
    """A team, department or location."""

    id: uuid.UUID
    name: str


class TicketRef(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    status: TicketStatus


class RatingOut(BaseModel):
    score: int
    comment: str | None
    created_at: datetime


class RatingIn(BaseModel):
    score: Annotated[int, Field(ge=1, le=5)]
    comment: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=2000)
    ] = None


class ReopenRequest(BaseModel):
    # Optional: what is still wrong. Added to the conversation as a reply.
    reason: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=20000)
    ] = None


class TicketDetail(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    description: str
    type: TicketType
    priority: TicketPriority
    status: TicketStatus
    source: TicketSource
    team: NamedRef | None
    department: NamedRef | None
    location: NamedRef | None
    owner: PersonRef | None
    helpers: list[PersonRef]
    tags: list[str]
    created_by: PersonRef
    created_at: datetime
    updated_at: datetime
    due_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    # Past its due time and not resolved or closed.
    is_overdue: bool
    reopen_count: int
    merged_into: TicketRef | None
    # Statuses this person may move the ticket to now. Empty for requesters.
    allowed_statuses: list[TicketStatus]
    rating: RatingOut | None


class TicketCreate(BaseModel):
    title: Title
    description: Description
    type: TicketType
    # Left out: the requester's own department and location.
    department_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    # Staff only: the person the ticket is for. Left out: yourself.
    requester_id: uuid.UUID | None = None
    # Staff only. Requesters' tickets start as MEDIUM.
    priority: TicketPriority | None = None
    # Staff only.
    tags: Tags = []


class TicketUpdate(BaseModel):
    """Only the fields that are sent are changed. tags replaces the list."""

    title: Title | None = None
    description: Description | None = None
    type: TicketType | None = None
    priority: TicketPriority | None = None
    tags: Tags | None = None
    # Send null to clear.
    department_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None


class AssignRequest(BaseModel):
    """The team, owner (one person) and helpers. Helpers replace the old list."""

    # Left out: the team stays. The owner may be empty only after a team change.
    team_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None
    helper_ids: Annotated[list[uuid.UUID], Field(max_length=20)] = []


class StatusChange(BaseModel):
    status: TicketStatus


class MergeRequest(BaseModel):
    target_id: uuid.UUID


class HistoryEntry(BaseModel):
    id: uuid.UUID
    action: str
    # The change in plain words, e.g. "Status: New → Assigned".
    summary: str
    # Empty when the system made the change.
    actor: PersonRef | None
    details: dict[str, Any]
    created_at: datetime
