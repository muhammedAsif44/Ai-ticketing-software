import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query, status

from app.core.email import send_email
from app.routers.deps import AdminDep, DbSession, StaffDep
from app.schemas.common import ListParams, Page
from app.schemas.customer import (
    ContactCreate,
    ContactOut,
    CustomerCreate,
    CustomerOut,
    CustomerUpdate,
)
from app.services import auth as auth_service
from app.services import customers as customers_service

router = APIRouter(prefix="/api/customers", tags=["customers"])

ListQuery = Annotated[ListParams, Query()]


@router.get("")
def list_customers(
    params: ListQuery, user: StaffDep, db: DbSession
) -> Page[CustomerOut]:
    return customers_service.list_customers(db, user, params)


@router.post("", status_code=status.HTTP_201_CREATED, responses={409: {}})
def create_customer(
    data: CustomerCreate, admin: AdminDep, db: DbSession
) -> CustomerOut:
    customer = customers_service.create_customer(db, data)
    db.commit()
    return customers_service.customer_out(db, customer)


@router.get("/{customer_id}", responses={404: {}})
def get_customer(customer_id: uuid.UUID, user: StaffDep, db: DbSession) -> CustomerOut:
    customer = customers_service.get_customer(db, user, customer_id)
    return customers_service.customer_out(db, customer)


@router.patch("/{customer_id}", responses={404: {}, 409: {}})
def update_customer(
    customer_id: uuid.UUID, data: CustomerUpdate, admin: AdminDep, db: DbSession
) -> CustomerOut:
    customer = customers_service.get_customer(db, admin, customer_id)
    customers_service.update_customer(db, customer, data)
    db.commit()
    return customers_service.customer_out(db, customer)


@router.get("/{customer_id}/contacts", responses={404: {}})
def list_contacts(
    customer_id: uuid.UUID, params: ListQuery, user: StaffDep, db: DbSession
) -> Page[ContactOut]:
    customer = customers_service.get_customer(db, user, customer_id)
    return customers_service.list_contacts(db, customer, params)


@router.post(
    "/{customer_id}/contacts",
    status_code=status.HTTP_201_CREATED,
    responses={400: {}, 404: {}, 409: {}},
)
def create_contact(
    customer_id: uuid.UUID,
    data: ContactCreate,
    admin: AdminDep,
    db: DbSession,
    background: BackgroundTasks,
) -> ContactOut:
    """Adds the person and emails them an invite link to set a password."""
    contact, token = customers_service.create_contact(db, customer_id, data)
    db.commit()
    subject, body = auth_service.invite_email(contact.user, token)
    background.add_task(send_email, contact.user.email, subject, body)
    return customers_service.contact_out(contact)
