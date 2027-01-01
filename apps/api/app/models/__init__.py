"""All database tables. Import from here so every model is registered.

Alembic reads Base.metadata, which only knows the models that were imported.
"""

from app.models.auth import AuthToken, RefreshToken
from app.models.base import Base
from app.models.catalogue import (
    CatalogueEntry,
    Category,
    IssueType,
    PriorityMatrixCell,
    Service,
    Subcategory,
)
from app.models.conversation import (
    ActivityLog,
    Attachment,
    Message,
    MessageMention,
    Notification,
    Rating,
    SavedReply,
)
from app.models.customer import Contact, Customer
from app.models.email import InboundEmail, OutboundEmail
from app.models.organisation import (
    Department,
    Location,
    NamedRecord,
    Team,
    TeamMember,
)
from app.models.project import Project, ProjectMember
from app.models.role import StaffRole
from app.models.settings import BusinessHours, PrioritySetting
from app.models.ticket import Tag, Ticket, TicketAssignee, TicketTag, ticket_number_seq
from app.models.user import User

__all__ = [
    "ActivityLog",
    "Attachment",
    "AuthToken",
    "Base",
    "BusinessHours",
    "CatalogueEntry",
    "Category",
    "Contact",
    "Customer",
    "Department",
    "InboundEmail",
    "IssueType",
    "Location",
    "Message",
    "MessageMention",
    "NamedRecord",
    "Notification",
    "OutboundEmail",
    "PriorityMatrixCell",
    "PrioritySetting",
    "Project",
    "ProjectMember",
    "Rating",
    "RefreshToken",
    "SavedReply",
    "Service",
    "StaffRole",
    "Subcategory",
    "Tag",
    "Team",
    "TeamMember",
    "Ticket",
    "TicketAssignee",
    "TicketTag",
    "User",
    "ticket_number_seq",
]
