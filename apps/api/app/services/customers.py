"""Customers (client companies) and their contacts. No HTTP code here."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session, contains_eager

from app.models import Contact, Customer, Project, User
from app.models.enums import UserRole
from app.schemas.common import ListParams, Page
from app.schemas.customer import (
    ContactCreate,
    ContactOut,
    ContactUpdate,
    CustomerCreate,
    CustomerOut,
    CustomerUpdate,
)
from app.services import auth as auth_service
from app.services import users as users_service
from app.services.access import visible_customers
from app.services.errors import ConflictError, NotFoundError, RuleError
from app.services.paging import matches, paginate, with_status
from app.services.unique import unique_or_raise

NAME_TAKEN = "A customer with this name already exists."
INACTIVE = "This customer is deactivated. Reactivate it before adding contacts."


# --- Response shapes ---


def _count_by_customer(
    db: Session, column: InstrumentedAttribute[uuid.UUID], ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    """Rows per customer. column: Contact.customer_id or Project.customer_id."""
    rows = db.execute(
        select(column, func.count()).where(column.in_(ids)).group_by(column)
    ).all()
    return {row[0]: row[1] for row in rows}


def customers_out(db: Session, customers: Sequence[Customer]) -> list[CustomerOut]:
    ids = [c.id for c in customers]
    contacts = _count_by_customer(db, Contact.customer_id, ids)
    projects = _count_by_customer(db, Project.customer_id, ids)
    return [
        CustomerOut(
            id=c.id,
            name=c.name,
            is_active=c.is_active,
            contact_count=contacts.get(c.id, 0),
            project_count=projects.get(c.id, 0),
            created_at=c.created_at,
        )
        for c in customers
    ]


def customer_out(db: Session, customer: Customer) -> CustomerOut:
    return customers_out(db, [customer])[0]


def contact_out(contact: Contact) -> ContactOut:
    user = contact.user
    return ContactOut(
        id=contact.id,
        customer_id=contact.customer_id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=contact.phone,
        job_title=contact.job_title,
        is_active=user.is_active,
        has_password=user.password_hash is not None,
        last_login_at=user.last_login_at,
    )


# --- Customers ---


def list_customers(db: Session, user: User, params: ListParams) -> Page[CustomerOut]:
    query = with_status(visible_customers(user), Customer.is_active, params.status)
    if params.search:
        query = query.where(matches(Customer.name, params.search))
    query = query.order_by(func.lower(Customer.name), Customer.id)
    rows, total = paginate(db, query, params)
    return Page(
        items=customers_out(db, rows),
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


def get_visible_customer(
    db: Session, user: User, customer_id: uuid.UUID
) -> Customer | None:
    return db.scalar(visible_customers(user).where(Customer.id == customer_id))


def get_customer(db: Session, user: User, customer_id: uuid.UUID) -> Customer:
    """404 when it does not exist or this user may not see it."""
    customer = get_visible_customer(db, user, customer_id)
    if customer is None:
        raise NotFoundError("Customer not found.")
    return customer


def _ensure_name_free(
    db: Session, name: str, except_id: uuid.UUID | None = None
) -> None:
    query = select(Customer.id).where(func.lower(Customer.name) == name.lower())
    if except_id is not None:
        query = query.where(Customer.id != except_id)
    if db.scalar(query) is not None:
        raise ConflictError(NAME_TAKEN)


def create_customer(db: Session, data: CustomerCreate) -> Customer:
    _ensure_name_free(db, data.name)
    customer = Customer(name=data.name)
    with unique_or_raise(db, ConflictError(NAME_TAKEN)):
        db.add(customer)
    return customer


def update_customer(db: Session, customer: Customer, data: CustomerUpdate) -> Customer:
    if data.name is not None and data.name != customer.name:
        _ensure_name_free(db, data.name, except_id=customer.id)
        with unique_or_raise(db, ConflictError(NAME_TAKEN)):
            customer.name = data.name
    if data.is_active is not None and data.is_active != customer.is_active:
        customer.is_active = data.is_active
        if not data.is_active:
            # Its contacts can no longer sign in: end their open sessions too.
            for user_id in db.scalars(
                select(Contact.user_id).where(Contact.customer_id == customer.id)
            ):
                auth_service.end_all_sessions(db, user_id)
    db.flush()
    return customer


# --- Contacts ---


def list_contacts(
    db: Session, customer: Customer, params: ListParams
) -> Page[ContactOut]:
    query = (
        select(Contact)
        .join(Contact.user)
        .options(contains_eager(Contact.user))
        .where(Contact.customer_id == customer.id)
    )
    query = with_status(query, User.is_active, params.status)
    if params.search:
        query = query.where(
            or_(
                matches(User.full_name, params.search),
                matches(User.email, params.search),
            )
        )
    query = query.order_by(func.lower(User.full_name), Contact.id)
    rows, total = paginate(db, query, params)
    return Page(
        items=[contact_out(c) for c in rows],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


def create_contact(
    db: Session, user: User, customer_id: uuid.UUID, data: ContactCreate
) -> tuple[Contact, str]:
    """A contact person and the token for their invite link."""
    customer = get_customer(db, user, customer_id)
    if not customer.is_active:
        raise RuleError(INACTIVE)
    user, token = auth_service.create_invited_user(
        db, data.email, data.full_name, UserRole.CUSTOMER
    )
    contact = Contact(
        customer=customer, user=user, phone=data.phone, job_title=data.job_title
    )
    db.add(contact)
    db.flush()
    return contact, token


def update_contact(
    db: Session, user: User, contact_id: uuid.UUID, data: ContactUpdate
) -> Contact:
    contact = db.get(Contact, contact_id)
    if contact is None or get_visible_customer(db, user, contact.customer_id) is None:
        raise NotFoundError("Contact not found.")
    sent = data.model_fields_set
    if data.full_name is not None:
        contact.user.full_name = data.full_name
    if "phone" in sent:
        contact.phone = data.phone
    if "job_title" in sent:
        contact.job_title = data.job_title
    if data.is_active is not None:
        users_service.set_active(db, contact.user, data.is_active)
    db.flush()
    return contact
