from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import User
from app.routers.deps import DbSession, require
from app.schemas.settings import PriorityMatrix, TicketRules
from app.services import ticket_priority, ticket_rules

router = APIRouter(prefix="/api/settings", tags=["settings"])

CanRead = Annotated[User, Depends(require("settings", "read"))]
CanUpdate = Annotated[User, Depends(require("settings", "update"))]


@router.get("/ticket-rules")
def get_ticket_rules(user: CanRead, db: DbSession) -> TicketRules:
    return ticket_rules.get_rules(db)


@router.put("/ticket-rules")
def update_ticket_rules(
    data: TicketRules, user: CanUpdate, db: DbSession
) -> TicketRules:
    """New rules apply to new tickets and to later priority changes."""
    rules = ticket_rules.update_rules(db, data)
    db.commit()
    return rules


@router.get("/priority-matrix")
def get_priority_matrix(user: CanRead, db: DbSession) -> PriorityMatrix:
    return ticket_priority.get_matrix(db)


@router.put("/priority-matrix")
def update_priority_matrix(
    data: PriorityMatrix, user: CanUpdate, db: DbSession
) -> PriorityMatrix:
    """Used for new tickets and later edits, never for existing tickets."""
    matrix = ticket_priority.update_matrix(db, data)
    db.commit()
    return matrix
