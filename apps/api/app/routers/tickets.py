"""Ticket routes. Rules live in app/services/tickets.py."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.models import User
from app.models.enums import TicketPriority, TicketStatus, TicketType, UserRole
from app.routers.deps import DbSession, StaffDep, TicketDep, require, require_role
from app.routers.limits import limit_tickets
from app.schemas.common import Page
from app.schemas.ticket import (
    AssignRequest,
    HistoryEntry,
    MergeRequest,
    RatingIn,
    ReopenRequest,
    StaffOption,
    StatusChange,
    TicketCreate,
    TicketDetail,
    TicketListItem,
    TicketRef,
    TicketUpdate,
)
from app.services import activity
from app.services import tickets as tickets_service
from app.services.ticket_list import Sort, TicketFilters, View
from app.services.ticket_list import list_tickets as list_page

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

CanRead = Annotated[User, Depends(require("tickets", "read"))]
CanCreate = Annotated[User, Depends(require("tickets", "create"))]
CanUpdate = Annotated[User, Depends(require("tickets", "update"))]
CanMerge = Annotated[User, Depends(require("tickets", "delete"))]
RequesterDep = Annotated[User, Depends(require_role(UserRole.CUSTOMER))]


@router.get("")
def list_tickets(
    user: CanRead,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    search: Annotated[str, Query(max_length=100)] = "",
    view: View = "all",
    status: Annotated[list[TicketStatus] | None, Query()] = None,
    priority: Annotated[list[TicketPriority] | None, Query()] = None,
    ticket_type: Annotated[list[TicketType] | None, Query(alias="type")] = None,
    team_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    owner_id: uuid.UUID | None = None,
    tag: Annotated[str, Query(max_length=50)] = "",
    sort: Sort = "-updated",
) -> Page[TicketListItem]:
    """One page of the tickets this person may see.

    search: a ticket number (1234 or TKT-1234), words, or part of a title.
    view: mine (I own or help; for requesters, their own), unassigned or
    overdue, each counting open tickets only.
    """
    filters = TicketFilters(
        search=search,
        view=view,
        status=status or [],
        priority=priority or [],
        type=ticket_type or [],
        team_id=team_id,
        department_id=department_id,
        owner_id=owner_id,
        tag=tag,
        sort=sort,
    )
    return list_page(db, user, filters, page, page_size)


@router.post(
    "",
    status_code=201,
    responses={400: {}, 404: {}, 429: {}},
    dependencies=[Depends(limit_tickets)],
)
def create_ticket(data: TicketCreate, user: CanCreate, db: DbSession) -> TicketDetail:
    ticket = tickets_service.create_ticket(db, user, data)
    db.commit()
    return tickets_service.ticket_detail(user, ticket)


@router.get("/staff", responses={403: {}})
def list_staff(user: StaffDep, db: DbSession) -> list[StaffOption]:
    """Active staff, for the owner filter. Staff only."""
    return tickets_service.all_staff(db)


# Declared before /{ticket_id}, so "requesters" is never read as a ticket id.
@router.get("/requesters", responses={403: {}})
def list_requesters(user: StaffDep, db: DbSession) -> list[StaffOption]:
    """People a ticket can be raised for. Staff only."""
    return tickets_service.requester_options(db)


@router.get("/{ticket_id}", responses={404: {}})
def get_ticket(ticket: TicketDep, user: CanRead) -> TicketDetail:
    return tickets_service.ticket_detail(user, ticket)


@router.patch("/{ticket_id}", responses={400: {}, 404: {}})
def update_ticket(
    data: TicketUpdate, ticket: TicketDep, user: CanUpdate, db: DbSession
) -> TicketDetail:
    tickets_service.update_ticket(db, user, ticket, data)
    db.commit()
    return tickets_service.ticket_detail(user, ticket)


@router.post("/{ticket_id}/assign", responses={400: {}, 404: {}})
def assign_ticket(
    data: AssignRequest, ticket: TicketDep, user: CanUpdate, db: DbSession
) -> TicketDetail:
    tickets_service.assign(
        db, user, ticket, data.owner_id, data.helper_ids, data.team_id
    )
    db.commit()
    return tickets_service.ticket_detail(user, ticket)


@router.post("/{ticket_id}/status", responses={400: {}, 404: {}})
def change_status(
    data: StatusChange, ticket: TicketDep, user: CanUpdate, db: DbSession
) -> TicketDetail:
    tickets_service.change_status(db, user, ticket, data.status)
    db.commit()
    return tickets_service.ticket_detail(user, ticket)


@router.post("/{ticket_id}/merge", responses={400: {}, 404: {}})
def merge_ticket(
    data: MergeRequest, ticket: TicketDep, user: CanMerge, db: DbSession
) -> TicketDetail:
    """Merge this ticket into another one. Returns the ticket it went into."""
    target = tickets_service.merge(db, user, ticket, data.target_id)
    db.commit()
    return tickets_service.ticket_detail(user, target)


@router.get("/{ticket_id}/merge-candidates", responses={404: {}})
def list_merge_candidates(
    ticket: TicketDep, user: CanMerge, db: DbSession, search: str | None = None
) -> list[TicketRef]:
    return tickets_service.merge_candidates(db, user, ticket, search)


@router.get("/{ticket_id}/history", responses={403: {}, 404: {}})
def get_history(ticket: TicketDep, user: StaffDep, db: DbSession) -> list[HistoryEntry]:
    """Every change, oldest first. Staff only."""
    return activity.history(db, ticket)


@router.get("/{ticket_id}/assignable", responses={404: {}})
def list_assignable(
    ticket: TicketDep,
    user: CanUpdate,
    db: DbSession,
    team_id: uuid.UUID | None = None,
) -> list[StaffOption]:
    """Staff who may own or help on this ticket, or would after moving it to
    team_id."""
    return tickets_service.assignable_staff(db, team_id or ticket.team_id)


# --- Requester portal: confirm the fix, reopen, rate ---


@router.post("/{ticket_id}/confirm", responses={400: {}, 403: {}, 404: {}})
def confirm_fixed(ticket: TicketDep, user: RequesterDep, db: DbSession) -> TicketDetail:
    """The requester confirms the fix: Resolved becomes Closed."""
    tickets_service.confirm_fixed(db, user, ticket)
    db.commit()
    return tickets_service.ticket_detail(user, ticket)


@router.post("/{ticket_id}/reopen", responses={400: {}, 403: {}, 404: {}})
def reopen_ticket(
    data: ReopenRequest, ticket: TicketDep, user: RequesterDep, db: DbSession
) -> TicketDetail:
    """Still not fixed: back to In progress, with an optional reason."""
    tickets_service.reopen(db, user, ticket, data.reason)
    db.commit()
    return tickets_service.ticket_detail(user, ticket)


@router.post("/{ticket_id}/rating", responses={400: {}, 403: {}, 404: {}, 409: {}})
def rate_ticket(
    data: RatingIn, ticket: TicketDep, user: RequesterDep, db: DbSession
) -> TicketDetail:
    """Score 1 to 5 after the ticket is closed. Once per ticket."""
    tickets_service.rate(db, user, ticket, data.score, data.comment)
    db.commit()
    return tickets_service.ticket_detail(user, ticket)
