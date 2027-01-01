import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import (
    Level,
    RequestType,
    TicketPriority,
    TicketSource,
    TicketStatus,
)
from app.schemas.catalogue import CatalogueRef
from app.schemas.tag import Tags
from app.schemas.text import OneLine

Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    OneLine,
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)
]


class TicketSummary(BaseModel):
    """One row in a ticket list."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    # Read from Ticket.display_number, shown as "IT-2026-1001".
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
    request_type: RequestType
    # Empty: not categorised.
    category: CatalogueRef | None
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


class Triage(BaseModel):
    """How staff judged the ticket, and where its priority comes from."""

    # Both empty on tickets older than the priority matrix.
    impact: Level | None
    urgency: Level | None
    # What the matrix gives for them now.
    matrix_priority: TicketPriority | None
    # True: someone set the priority by hand, for this reason.
    overridden: bool
    reason: str | None


class TicketDetail(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    description: str
    request_type: RequestType
    category: CatalogueRef | None
    subcategory: CatalogueRef | None
    service: CatalogueRef | None
    issue_type: CatalogueRef | None
    priority: TicketPriority
    # Staff only. Empty for requesters.
    triage: Triage | None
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


class ClassificationIn(BaseModel):
    """What a ticket is about. On an edit, only the fields sent are changed;
    null clears a category, subcategory, service or issue type."""

    request_type: RequestType | None = None
    category_id: uuid.UUID | None = None
    subcategory_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    # Only for incidents.
    issue_type_id: uuid.UUID | None = None
    # Staff only. The server works out the priority from these two.
    impact: Level | None = None
    urgency: Level | None = None


class TicketCreate(ClassificationIn):
    title: Title
    description: Description
    request_type: RequestType  # pyright: ignore[reportIncompatibleVariableOverride, reportGeneralTypeIssues]
    # Left out: the requester's own department and location.
    department_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    # Staff only: the person the ticket is for. Left out: yourself.
    requester_id: uuid.UUID | None = None
    # Staff only.
    tags: Tags = []


class TicketUpdate(ClassificationIn):
    """Only the fields that are sent are changed. tags replaces the list."""

    title: Title | None = None
    description: Description | None = None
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


class PriorityOverride(BaseModel):
    priority: TicketPriority
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]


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
