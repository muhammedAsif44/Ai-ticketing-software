"""All database tables. Import from here so every model is registered.

Alembic reads Base.metadata, which only knows the models that were imported.
"""

from app.models.base import Base
from app.models.conversation import (
    ActivityLog,
    Attachment,
    Message,
    Notification,
    Rating,
    SavedReply,
)
from app.models.customer import Contact, Customer
from app.models.project import Project, ProjectMember
from app.models.settings import PrioritySetting
from app.models.ticket import Tag, Ticket, TicketAssignee, TicketTag, ticket_number_seq
from app.models.user import User

__all__ = [
    "ActivityLog",
    "Attachment",
    "Base",
    "Contact",
    "Customer",
    "Message",
    "Notification",
    "PrioritySetting",
    "Project",
    "ProjectMember",
    "Rating",
    "SavedReply",
    "Tag",
    "Ticket",
    "TicketAssignee",
    "TicketTag",
    "User",
    "ticket_number_seq",
]
