"""Read-only ticket routes. They exist now to prove the permission rules;
Step 5 adds create, edit, filters and paging."""

from fastapi import APIRouter

from app.models import Ticket
from app.routers.deps import CurrentUserDep, DbSession, TicketDep
from app.schemas.ticket import TicketSummary
from app.services.access import visible_tickets

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


@router.get("")
def list_tickets(user: CurrentUserDep, db: DbSession) -> list[TicketSummary]:
    query = visible_tickets(user).order_by(Ticket.number.desc()).limit(100)
    return [TicketSummary.model_validate(t) for t in db.scalars(query)]


@router.get("/{ticket_id}", responses={404: {}})
def get_ticket(ticket: TicketDep) -> TicketSummary:
    return TicketSummary.model_validate(ticket)
