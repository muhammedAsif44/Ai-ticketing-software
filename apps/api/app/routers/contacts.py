import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import User
from app.routers.deps import DbSession, require
from app.schemas.customer import ContactOut, ContactUpdate
from app.services import customers as customers_service

router = APIRouter(prefix="/api/contacts", tags=["customers"])

CanUpdate = Annotated[User, Depends(require("customers", "update"))]


@router.patch("/{contact_id}", responses={404: {}})
def update_contact(
    contact_id: uuid.UUID, data: ContactUpdate, user: CanUpdate, db: DbSession
) -> ContactOut:
    """Edit a contact. is_active: false stops them signing in."""
    contact = customers_service.update_contact(db, user, contact_id, data)
    db.commit()
    return customers_service.contact_out(contact)
