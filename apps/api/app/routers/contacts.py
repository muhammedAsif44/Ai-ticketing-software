import uuid

from fastapi import APIRouter

from app.routers.deps import AdminDep, DbSession
from app.schemas.customer import ContactOut, ContactUpdate
from app.services import customers as customers_service

router = APIRouter(prefix="/api/contacts", tags=["customers"])


@router.patch("/{contact_id}", responses={404: {}})
def update_contact(
    contact_id: uuid.UUID, data: ContactUpdate, admin: AdminDep, db: DbSession
) -> ContactOut:
    """Edit a contact. is_active: false stops them signing in."""
    contact = customers_service.update_contact(db, contact_id, data)
    db.commit()
    return customers_service.contact_out(contact)
