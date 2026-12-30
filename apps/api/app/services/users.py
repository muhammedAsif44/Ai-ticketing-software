"""User accounts (admin work). No HTTP code here."""

import uuid
from collections.abc import Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models import Contact, Customer, StaffRole, User
from app.models.enums import UserRole
from app.schemas.auth import CurrentUser, InviteRequest
from app.schemas.common import ListParams, Page
from app.schemas.user import UserListItem, UserUpdate
from app.services import auth as auth_service
from app.services import permissions
from app.services.access import customer_id_of, visible_customers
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
            staff_role_id=u.staff_role_id,
            role_label=permissions.role_label(u),
            is_active=u.is_active,
            has_password=u.password_hash is not None,
            last_login_at=u.last_login_at,
            customer_name=companies.get(u.id),
        )
        for u in users
    ]


def _visible_contact_ids(viewer: User) -> Select[tuple[uuid.UUID]]:
    """User ids of the contacts at companies this person may see."""
    companies = visible_customers(viewer).with_only_columns(Customer.id)
    return select(Contact.user_id).where(Contact.customer_id.in_(companies))


def _ensure_visible(db: Session, actor: User, person: User) -> None:
    """A contact of a company the actor may not see is "not found"."""
    if person.role != UserRole.CUSTOMER or permissions.sees_every_project(actor):
        return
    query = _visible_contact_ids(actor).where(Contact.user_id == person.id)
    if db.scalar(query) is None:
        raise NotFoundError("User not found.")


def list_users(
    db: Session, viewer: User, params: ListParams, role: UserRole | None = None
) -> Page[UserListItem]:
    query = with_status(select(User), User.is_active, params.status)
    if not permissions.sees_every_project(viewer):
        # Staff are listed for everyone; contacts only for visible companies.
        query = query.where(
            or_(
                User.role != UserRole.CUSTOMER,
                User.id.in_(_visible_contact_ids(viewer)),
            )
        )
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


def current_user_out(db: Session, user: User) -> CurrentUser:
    """The signed-in person, with what they may do."""
    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        customer_id=customer_id_of(db, user),
        role_label=permissions.role_label(user),
        permissions=permissions.to_json(permissions.effective(user)),
        ticket_scope=permissions.scope_of(user.role, user.staff_role),
    )


def _staff_role(db: Session, role_id: uuid.UUID | None) -> StaffRole | None:
    if role_id is None:
        return None
    role = db.get(StaffRole, role_id)
    if role is None:
        raise NotFoundError("Role not found.")
    return role


def _ensure_can_give(actor: User, role: UserRole, staff_role: StaffRole | None) -> None:
    """Nobody gives someone more rights than they have themselves."""
    if role == UserRole.ADMIN and actor.role != UserRole.ADMIN:
        raise RuleError("Only an admin can make someone an admin.")
    permissions.ensure_within(
        actor,
        permissions.rights_of(role, staff_role),
        permissions.scope_of(role, staff_role),
    )


def _ensure_can_manage(actor: User, person: User) -> None:
    """Only admins change admins; nobody changes someone with more rights."""
    if actor.role == UserRole.ADMIN:
        return
    if person.role == UserRole.ADMIN:
        raise RuleError("Only an admin can change an admin's account.")
    scope = permissions.scope_of(person.role, person.staff_role)
    if permissions.missing_rights(actor, permissions.effective(person), scope):
        raise RuleError("You cannot change someone who has rights you do not have.")


def invite(db: Session, actor: User, data: InviteRequest) -> tuple[User, str]:
    """A new account without a password, and the token for its invite link."""
    staff_role = _staff_role(db, data.staff_role_id)
    _ensure_can_give(actor, data.role, staff_role)
    if data.customer_id is not None:
        query = visible_customers(actor).where(Customer.id == data.customer_id)
        if db.scalar(query) is None:
            raise auth_service.CustomerNotFoundError("Customer not found.")
    user, token = auth_service.invite_user(db, data)
    user.staff_role = staff_role
    db.flush()
    return user, token


def update_user(db: Session, actor: User, user_id: uuid.UUID, data: UserUpdate) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    _ensure_visible(db, actor, user)
    is_self = user.id == actor.id
    if data.role == UserRole.ADMIN and actor.role != UserRole.ADMIN:
        raise RuleError("Only an admin can make someone an admin.")
    _ensure_can_manage(actor, user)
    if data.is_active is False and is_self:
        # Also keeps at least one active admin: the one making the change.
        raise RuleError("You cannot deactivate your own account.")
    if data.role is not None and (data.role, data.staff_role_id) != (
        user.role,
        user.staff_role_id,
    ):
        if is_self:
            raise RuleError("You cannot change your own role.")
        if user.role not in STAFF_ROLES or data.role not in STAFF_ROLES:
            # A customer user belongs to a company; staff do not.
            raise RuleError("Role can only change between staff roles.")
        staff_role = _staff_role(db, data.staff_role_id)
        _ensure_can_give(actor, data.role, staff_role)
        user.role = data.role
        user.staff_role = staff_role
    if data.full_name is not None:
        user.full_name = data.full_name
    if data.is_active is not None:
        set_active(db, user, data.is_active)
    db.flush()
    return user
