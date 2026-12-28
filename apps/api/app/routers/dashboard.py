from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import User
from app.routers.deps import DbSession, require
from app.schemas.ticket import TicketCounts
from app.services import ticket_list

router = APIRouter(prefix="/api/dashboard", tags=["tickets"])

CanRead = Annotated[User, Depends(require("tickets", "read"))]


@router.get("")
def get_dashboard(user: CanRead, db: DbSession) -> TicketCounts:
    """Open, unassigned, overdue and resolved-this-week counts."""
    return ticket_list.counts(db, user)
