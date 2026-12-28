"""Ticket routes. Rules live in app/services/tickets.py."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.models import Ticket, User
from app.routers.deps import DbSession, StaffDep, TicketDep, require
from app.schemas.ticket import (
    AssignRequest,
    HistoryEntry,
    MergeRequest,
    ProjectOption,
    StaffOption,
    StatusChange,
    TicketCreate,
    TicketDetail,
    TicketRef,
    TicketSummary,
    TicketUpdate,
)
from app.services import activity
from app.services import tickets as tickets_service
from app.services.access import visible_tickets

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

CanRead = Annotated[User, Depends(require("tickets", "read"))]
CanCreate = Annotated[User, Depends(require("tickets", "create"))]
CanUpdate = Annotated[User, Depends(require("tickets", "update"))]
CanMerge = Annotated[User, Depends(require("tickets", "delete"))]


@router.get("")
def list_tickets(user: CanRead, db: DbSession) -> list[TicketSummary]:
    query = visible_tickets(user).order_by(Ticket.number.desc()).limit(100)
    return [TicketSummary.model_validate(t) for t in db.scalars(query)]


@router.post("", status_code=status.HTTP_201_CREATED, responses={400: {}, 404: {}})
def create_ticket(data: TicketCreate, user: CanCreate, db: DbSession) -> TicketDetail:
    ticket = tickets_service.create_ticket(db, user, data)
    db.commit()
    return tickets_service.ticket_detail(user, ticket)


# Declared before /{ticket_id}, so "projects" is never read as a ticket id.
@router.get("/projects")
def list_raise_projects(user: CanCreate, db: DbSession) -> list[ProjectOption]:
    """Projects this person may raise a ticket in."""
    return tickets_service.raise_options(db, user)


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
    tickets_service.assign(db, user, ticket, data.owner_id, data.helper_ids)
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
    ticket: TicketDep, user: CanUpdate, db: DbSession
) -> list[StaffOption]:
    """Staff who may own or help on this ticket."""
    return tickets_service.assignable_staff(db, ticket)
