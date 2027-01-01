"""The priority matrix: impact and urgency give a ticket's priority."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PriorityMatrixCell
from app.models.enums import Level, TicketPriority
from app.schemas.settings import MatrixCell, PriorityMatrix

# Used when nobody has judged the ticket yet: from a requester or an email.
DEFAULT_LEVEL = Level.MEDIUM


def get_matrix(db: Session) -> PriorityMatrix:
    cells = {(c.impact, c.urgency): c for c in db.scalars(select(PriorityMatrixCell))}
    return PriorityMatrix(
        cells=[
            MatrixCell(impact=i, urgency=u, priority=cells[i, u].priority)
            for i in Level
            for u in Level
        ]
    )


def update_matrix(db: Session, data: PriorityMatrix) -> PriorityMatrix:
    """Used for new tickets and later edits. Existing tickets stay as they are."""
    for cell in data.cells:
        row = db.get_one(PriorityMatrixCell, (cell.impact, cell.urgency))
        row.priority = cell.priority
    db.flush()
    return get_matrix(db)


def calculate(db: Session, impact: Level, urgency: Level) -> TicketPriority:
    return db.get_one(PriorityMatrixCell, (impact, urgency)).priority
