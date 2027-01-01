"""User accounts (admin work). No HTTP code here."""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.models import Department, Location, StaffRole, TeamMember, User
from app.models.enums import UserRole
from app.schemas.auth import CurrentUser, InviteRequest
from app.schemas.common import ListParams, Page
from app.schemas.user import UserListItem, UserUpdate
from app.services import auth as auth_service
from app.services import permissions
from app.services import tickets as tickets_service
from app.services.auth import end_all_sessions
from app.services.errors import NotFoundError, RuleError
from app.services.paging import matches, paginate, with_status


def set_active(db: Session, user: User, active: bool) -> None:
    """Turn sign-in on or off. Turning it off also signs them out everywhere."""
    user.is_active = active
    if not active:
        end_all_sessions(db, user.id)


def _names(
    db: Session, model: type[Department] | type[Location], ids: set[uuid.UUID | None]
) -> dict[uuid.UUID | None, str]:
    rows = db.execute(select(model.id, model.name).where(model.id.in_(ids - {None})))
    return {row[0]: row[1] for row in rows.tuples()}


def users_out(db: Session, users: Sequence[User]) -> list[UserListItem]:
    departments = _names(db, Department, {u.department_id for u in users})
    locations = _names(db, Location, {u.location_id for u in users})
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
            department_id=u.department_id,
            department_name=departments.get(u.department_id),
            location_id=u.location_id,
            location_name=locations.get(u.location_id),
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


def current_user_out(user: User) -> CurrentUser:
    """The signed-in person, with what they may do."""
    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        department_id=user.department_id,
        location_id=user.location_id,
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
    user, token = auth_service.invite_user(db, data)
    user.staff_role = staff_role
    db.flush()
    return user, token


def update_user(db: Session, actor: User, user_id: uuid.UUID, data: UserUpdate) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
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
        staff_role = _staff_role(db, data.staff_role_id)
        _ensure_can_give(actor, data.role, staff_role)
        user.role = data.role
        user.staff_role = staff_role
        if data.role == UserRole.CUSTOMER:  # requesters are on no team
            db.execute(delete(TeamMember).where(TeamMember.user_id == user.id))
    auth_service.set_placement(db, user, data)
    if data.full_name is not None:
        user.full_name = data.full_name
    if data.is_active is not None:
        set_active(db, user, data.is_active)
    if user.role == UserRole.CUSTOMER or not user.is_active:
        tickets_service.release_open_tickets(db, actor, user)
    db.flush()
    return user
