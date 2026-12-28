"""Who may see what. Every query for a user's data must start here.

- Admin: everything.
- Agent: projects where they are a team member, those projects' customers,
  and those projects' tickets. A custom role with ticket scope ALL sees
  every project, like an admin (app/services/permissions.py).
- Customer: their own company, its projects and its tickets only.
"""

import uuid

from sqlalchemy import ScalarSelect, Select, select
from sqlalchemy.orm import Session

from app.models import Contact, Customer, Project, ProjectMember, Ticket, User
from app.models.enums import UserRole
from app.services.permissions import sees_every_project


def customer_id_of(db: Session, user: User) -> uuid.UUID | None:
    """The company a customer user belongs to. None for staff."""
    if user.role != UserRole.CUSTOMER:
        return None
    return db.scalar(select(Contact.customer_id).where(Contact.user_id == user.id))


def can_sign_in(db: Session, user: User) -> bool:
    """Active user; a customer also needs an active company."""
    if not user.is_active:
        return False
    if user.role != UserRole.CUSTOMER:
        return True
    company_active = db.scalar(
        select(Customer.is_active)
        .join(Contact, Contact.customer_id == Customer.id)
        .where(Contact.user_id == user.id)
    )
    return bool(company_active)


def _team_project_ids(user: User) -> Select[tuple[uuid.UUID]]:
    return select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)


def _company_id(user: User) -> ScalarSelect[uuid.UUID]:
    # A customer without a contact row gets nothing (NULL matches no row).
    return (
        select(Contact.customer_id).where(Contact.user_id == user.id).scalar_subquery()
    )


def visible_projects(user: User) -> Select[tuple[Project]]:
    query = select(Project)
    if sees_every_project(user):
        return query
    if user.role == UserRole.CUSTOMER:
        return query.where(Project.customer_id == _company_id(user))
    return query.where(Project.id.in_(_team_project_ids(user)))


def visible_customers(user: User) -> Select[tuple[Customer]]:
    query = select(Customer)
    if sees_every_project(user):
        return query
    if user.role == UserRole.CUSTOMER:
        return query.where(Customer.id == _company_id(user))
    team_customers = select(Project.customer_id).where(
        Project.id.in_(_team_project_ids(user))
    )
    return query.where(Customer.id.in_(team_customers))


def visible_tickets(user: User) -> Select[tuple[Ticket]]:
    """A query of only the tickets this user is allowed to see."""
    query = select(Ticket)
    if sees_every_project(user):
        return query
    project_ids = visible_projects(user).with_only_columns(Project.id)
    return query.where(Ticket.project_id.in_(project_ids))


def get_visible_ticket(db: Session, user: User, ticket_id: uuid.UUID) -> Ticket | None:
    return db.scalar(visible_tickets(user).where(Ticket.id == ticket_id))
