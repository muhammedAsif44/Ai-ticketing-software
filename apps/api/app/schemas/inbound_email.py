import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.ticket import ProjectOption


class InboundEmailOut(BaseModel):
    """An email waiting in the review list."""

    id: uuid.UUID
    from_address: str
    from_name: str | None
    subject: str
    body: str
    reason: str | None
    customer_name: str | None
    # Where staff may file it: the sender's company's active projects.
    projects: list[ProjectOption]
    received_at: datetime


class ReviewTicketIn(BaseModel):
    project_id: uuid.UUID


class ReviewResult(BaseModel):
    ticket_id: uuid.UUID
    number: str
