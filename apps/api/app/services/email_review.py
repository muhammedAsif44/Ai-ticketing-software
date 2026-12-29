"""The review list: emails from known contacts whose project is unclear."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.models.customer import Contact
from app.models.email import InboundEmail
from app.models.enums import InboundStatus
from app.models.project import Project
from app.models.user import User
from app.schemas.inbound_email import InboundEmailOut, ReviewResult
from app.schemas.ticket import ProjectOption
from app.services import email_in, permissions
from app.services.access import visible_projects
from app.services.errors import ConflictError, NotFoundError, RuleError


def _company_projects(db: Session, staff: User, email: InboundEmail) -> list[Project]:
    """The sender's company's active projects that this staff member can see."""
    if email.sender is None:
        return []
    customer_id = db.scalar(
        select(Contact.customer_id).where(Contact.user_id == email.sender.id)
    )
    if customer_id is None:
        return []
    return list(
        db.scalars(
            visible_projects(staff)
            .where(Project.customer_id == customer_id, Project.is_active)
            .order_by(Project.name)
        )
    )


def _waiting(db: Session) -> list[InboundEmail]:
    return list(
        db.scalars(
            select(InboundEmail)
            .where(InboundEmail.status == InboundStatus.NEEDS_REVIEW)
            .order_by(InboundEmail.created_at.desc())
            .limit(200)
        )
    )


def review_list(db: Session, staff: User) -> list[InboundEmailOut]:
    """Waiting emails this person may file: they see one of the company's projects."""
    every = permissions.sees_every_project(staff)
    items: list[InboundEmailOut] = []
    for email in _waiting(db):
        projects = _company_projects(db, staff, email)
        if not projects and not every:
            continue
        items.append(
            InboundEmailOut(
                id=email.id,
                from_address=email.from_address,
                from_name=email.from_name,
                subject=email.subject,
                body=email.body,
                reason=email.reason,
                customer_name=projects[0].customer.name if projects else None,
                projects=[
                    ProjectOption(id=p.id, name=p.name, customer_name=p.customer.name)
                    for p in projects
                ],
                received_at=email.created_at,
            )
        )
    return items


def _claim(db: Session, staff: User, email_id: uuid.UUID) -> InboundEmail:
    email = db.get(InboundEmail, email_id, with_for_update=True)
    if email is None or email.status != InboundStatus.NEEDS_REVIEW:
        if email is None:
            raise NotFoundError("Email not found.")
        raise ConflictError("Someone already handled this email.")
    email.handled_by_id = staff.id
    email.handled_at = clock.utcnow()
    return email


def file_as_ticket(
    db: Session, staff: User, email_id: uuid.UUID, project_id: uuid.UUID
) -> ReviewResult:
    email = _claim(db, staff, email_id)
    project = next(
        (p for p in _company_projects(db, staff, email) if p.id == project_id), None
    )
    if project is None:
        raise RuleError("Choose one of the sender's company projects.")
    sender = email.sender
    if sender is None or not sender.is_active:
        raise RuleError("The sender's account is no longer active.")
    ticket = email_in.open_ticket(db, sender, project, email)
    db.flush()
    return ReviewResult(ticket_id=ticket.id, number=ticket.display_number)


def dismiss(db: Session, staff: User, email_id: uuid.UUID) -> None:
    email = _claim(db, staff, email_id)
    email.status = InboundStatus.DISMISSED
    db.flush()
