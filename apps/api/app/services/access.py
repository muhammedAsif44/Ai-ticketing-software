"""Who may see what. Every ticket query for a user must start here.

- Admin: every ticket.
- Agent: tickets in projects where they are a team member.
- Customer: tickets in their own company's projects only.
"""

import uuid

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models import Contact, Project, ProjectMember, Ticket, User
from app.models.enums import UserRole


def customer_id_of(db: Session, user: User) -> uuid.UUID | None:
    """The company a customer user belongs to. None for staff."""
    if user.role != UserRole.CUSTOMER:
        return None
    return db.scalar(select(Contact.customer_id).where(Contact.user_id == user.id))


def visible_tickets(user: User) -> Select[tuple[Ticket]]:
    """A query of only the tickets this user is allowed to see."""
    query = select(Ticket)
    match user.role:
        case UserRole.ADMIN:
            return query
        case UserRole.AGENT:
            my_projects = select(ProjectMember.project_id).where(
                ProjectMember.user_id == user.id
            )
            return query.where(Ticket.project_id.in_(my_projects))
        case UserRole.CUSTOMER:
            # A customer without a contact row gets nothing (NULL matches no row).
            my_company = (
                select(Contact.customer_id)
                .where(Contact.user_id == user.id)
                .scalar_subquery()
            )
            company_projects = select(Project.id).where(
                Project.customer_id == my_company
            )
            return query.where(Ticket.project_id.in_(company_projects))


def get_visible_ticket(db: Session, user: User, ticket_id: uuid.UUID) -> Ticket | None:
    return db.scalar(visible_tickets(user).where(Ticket.id == ticket_id))
