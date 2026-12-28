"""Read-only ticket routes. They exist now to prove the permission rules;
Step 5 adds create, edit, filters and paging."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import Ticket, User
from app.routers.deps import DbSession, TicketDep, require
from app.schemas.ticket import TicketSummary
from app.services.access import visible_tickets

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

CanRead = Annotated[User, Depends(require("tickets", "read"))]


@router.get("")
def list_tickets(user: CanRead, db: DbSession) -> list[TicketSummary]:
    query = visible_tickets(user).order_by(Ticket.number.desc()).limit(100)
    return [TicketSummary.model_validate(t) for t in db.scalars(query)]


@router.get("/{ticket_id}", responses={404: {}})
def get_ticket(ticket: TicketDep) -> TicketSummary:
    return TicketSummary.model_validate(ticket)
