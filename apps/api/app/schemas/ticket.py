import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TicketPriority, TicketStatus


class TicketSummary(BaseModel):
    """Minimal ticket shape. Step 5 adds the full ticket screens and fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    # Read from Ticket.display_number, shown as "TKT-1001".
    number: str = Field(validation_alias="display_number")
    title: str
    status: TicketStatus
    priority: TicketPriority
    project_id: uuid.UUID
    due_at: datetime | None
    created_at: datetime
