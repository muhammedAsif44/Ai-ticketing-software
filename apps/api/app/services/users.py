"""User accounts (admin work). No HTTP code here."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Contact, Customer, User
from app.models.enums import UserRole
from app.schemas.common import ListParams, Page
from app.schemas.user import UserListItem, UserUpdate
from app.services.auth import end_all_sessions
from app.services.errors import NotFoundError, RuleError
from app.services.paging import matches, paginate, with_status

STAFF_ROLES = {UserRole.ADMIN, UserRole.AGENT}


def set_active(db: Session, user: User, active: bool) -> None:
    """Turn sign-in on or off. Turning it off also signs them out everywhere."""
    user.is_active = active
    if not active:
        end_all_sessions(db, user.id)


def users_out(db: Session, users: Sequence[User]) -> list[UserListItem]:
    customer_ids = [u.id for u in users if u.role == UserRole.CUSTOMER]
    rows = db.execute(
        select(Contact.user_id, Customer.name)
        .join(Customer, Customer.id == Contact.customer_id)
        .where(Contact.user_id.in_(customer_ids))
    ).tuples()
    companies = {user_id: name for user_id, name in rows}
    return [
        UserListItem(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            is_active=u.is_active,
            has_password=u.password_hash is not None,
            last_login_at=u.last_login_at,
            customer_name=companies.get(u.id),
        )
        for u in users
    ]


def list_users(
    db: Session, params: ListParams, role: UserRole | None = None
) -> Page[UserListItem]:
    query = with_status(select(User), User.is_active, params.status)
    if role is not None:
        query = query.where(User.role == role)
    if params.search:
        query = query.where(
            or_(
                matches(User.full_name, params.search),
                matches(User.email, params.search),
            )
        )
    query = query.order_by(User.role, func.lower(User.full_name), User.id)
    rows, total = paginate(db, query, params)
    return Page(
        items=users_out(db, rows),
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


def update_user(db: Session, admin: User, user_id: uuid.UUID, data: UserUpdate) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    is_self = user.id == admin.id
    if data.is_active is False and is_self:
        # Also keeps at least one active admin: the one making the change.
        raise RuleError("You cannot deactivate your own account.")
    if data.role is not None and data.role != user.role:
        if is_self:
            raise RuleError("You cannot change your own role.")
        if user.role not in STAFF_ROLES or data.role not in STAFF_ROLES:
            # A customer user belongs to a company; staff do not.
            raise RuleError("Role can only change between Admin and Support staff.")
        user.role = data.role
    if data.full_name is not None:
        user.full_name = data.full_name
    if data.is_active is not None:
        set_active(db, user, data.is_active)
    db.flush()
    return user
