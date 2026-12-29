import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.models.user import User
from app.routers.deps import DbSession, StaffDep, require
from app.schemas.inbound_email import InboundEmailOut, ReviewResult, ReviewTicketIn
from app.services import email_review

router = APIRouter(prefix="/api/inbound-emails", tags=["email"])

# Filing an email raises a ticket for the customer: the same right.
CanRaise = Annotated[User, Depends(require("tickets", "create"))]


@router.get("")
def list_review_emails(
    staff: StaffDep, user: CanRaise, db: DbSession
) -> list[InboundEmailOut]:
    """Emails from customer contacts that wait for staff to choose the project."""
    return email_review.review_list(db, staff)


@router.post("/{email_id}/ticket", responses={400: {}, 404: {}, 409: {}})
def file_review_email(
    email_id: uuid.UUID,
    data: ReviewTicketIn,
    staff: StaffDep,
    user: CanRaise,
    db: DbSession,
) -> ReviewResult:
    """Make a ticket from the email, in the chosen project."""
    result = email_review.file_as_ticket(db, staff, email_id, data.project_id)
    db.commit()
    return result


@router.post("/{email_id}/dismiss", status_code=204, responses={404: {}, 409: {}})
def dismiss_review_email(
    email_id: uuid.UUID, staff: StaffDep, user: CanRaise, db: DbSession
) -> None:
    email_review.dismiss(db, staff, email_id)
    db.commit()
