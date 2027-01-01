"""Custom staff roles (admin work). No HTTP code here.

The built-in roles (Admin, Support engineer, Requester) live in code, in
app/services/permissions.py, and are only shown here.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import StaffRole, User
from app.models.enums import TicketScope, UserRole
from app.schemas.role import (
    ActionOut,
    ModuleOut,
    RoleCreate,
    RoleOut,
    RolesOverview,
    RoleUpdate,
)
from app.schemas.user import RoleOption
from app.services import permissions
from app.services.errors import ConflictError, NotFoundError, RuleError
from app.services.unique import unique_or_raise

NAME_TAKEN = "A role with this name already exists."
NAME_RESERVED = "This name belongs to a built-in role. Choose another name."
ADMIN_TEXT = "Everything. Cannot be changed."
SUPPORT_TEXT = "The default for staff: works on their teams' tickets."
CUSTOMER_TEXT = "Employees who ask for help: raise tickets and reply. Fixed."


def _modules() -> list[ModuleOut]:
    return [
        ModuleOut(
            key=module.key,
            label=module.label,
            actions=[
                ActionOut(action=action, hint=module.hints[action])
                for action in permissions.ACTIONS
                if action in module.hints
            ],
        )
        for module in permissions.MODULES
    ]


def role_out(role: StaffRole, people: int) -> RoleOut:
    rights = permissions.rights_of(UserRole.AGENT, role)
    return RoleOut(
        id=role.id,
        kind="custom",
        name=role.name,
        description=role.description,
        ticket_scope=role.ticket_scope,
        permissions=permissions.to_json(rights),
        people=people,
    )


def people_with(db: Session, role_id: uuid.UUID) -> int:
    query = select(func.count()).select_from(User).where(User.staff_role_id == role_id)
    return db.scalar(query) or 0


def _custom_roles(db: Session) -> list[StaffRole]:
    query = select(StaffRole).order_by(func.lower(StaffRole.name), StaffRole.id)
    return list(db.scalars(query))


def overview(db: Session) -> RolesOverview:
    """The rights table, the built-in roles, then custom roles by name."""
    admins = supports = customers = 0
    custom: dict[uuid.UUID, int] = {}
    rows = db.execute(
        select(User.role, User.staff_role_id, func.count()).group_by(
            User.role, User.staff_role_id
        )
    ).tuples()
    for role, staff_role_id, count in rows:
        if role == UserRole.ADMIN:
            admins += count
        elif role == UserRole.CUSTOMER:
            customers += count
        elif staff_role_id is None:
            supports += count
        else:
            custom[staff_role_id] = count
    built_in = [
        RoleOut(
            id=None,
            kind="admin",
            name=permissions.ADMIN_NAME,
            description=ADMIN_TEXT,
            ticket_scope=TicketScope.ALL,
            permissions=permissions.to_json(permissions.ALL_RIGHTS),
            people=admins,
        ),
        RoleOut(
            id=None,
            kind="support",
            name=permissions.SUPPORT_NAME,
            description=SUPPORT_TEXT,
            ticket_scope=TicketScope.TEAM,
            permissions=permissions.to_json(permissions.SUPPORT_STAFF),
            people=supports,
        ),
        RoleOut(
            id=None,
            kind="customer",
            name=permissions.CUSTOMER_NAME,
            description=CUSTOMER_TEXT,
            ticket_scope=None,
            permissions=permissions.to_json(permissions.CUSTOMER),
            people=customers,
        ),
    ]
    return RolesOverview(
        modules=_modules(),
        roles=built_in
        + [role_out(role, custom.get(role.id, 0)) for role in _custom_roles(db)],
    )


def role_options(db: Session) -> list[RoleOption]:
    """Roles an account can have, for the user form."""
    return [
        RoleOption(
            role=UserRole.ADMIN,
            staff_role_id=None,
            name=permissions.ADMIN_NAME,
            description=ADMIN_TEXT,
        ),
        RoleOption(
            role=UserRole.AGENT,
            staff_role_id=None,
            name=permissions.SUPPORT_NAME,
            description=SUPPORT_TEXT,
        ),
        RoleOption(
            role=UserRole.CUSTOMER,
            staff_role_id=None,
            name=permissions.CUSTOMER_NAME,
            description=CUSTOMER_TEXT,
        ),
    ] + [
        RoleOption(
            role=UserRole.AGENT,
            staff_role_id=role.id,
            name=role.name,
            description=role.description,
        )
        for role in _custom_roles(db)
    ]


def get_role(db: Session, role_id: uuid.UUID) -> StaffRole:
    role = db.get(StaffRole, role_id)
    if role is None:
        raise NotFoundError("Role not found.")
    return role


def _ensure_name_free(db: Session, name: str, role_id: uuid.UUID | None = None) -> None:
    if name.lower() in permissions.RESERVED_NAMES:
        raise ConflictError(NAME_RESERVED)
    query = select(StaffRole.id).where(func.lower(StaffRole.name) == name.lower())
    if role_id is not None:
        query = query.where(StaffRole.id != role_id)
    if db.scalar(query) is not None:
        raise ConflictError(NAME_TAKEN)


def _rights(
    raw: dict[permissions.Module, list[permissions.Action]],
) -> permissions.Perms:
    rights = permissions.normalize(raw)
    if not rights:
        raise RuleError("Give the role at least one right.")
    return rights


def _ensure_can_manage(actor: User, role: StaffRole) -> None:
    """Nobody changes their own role, or a role with rights they lack."""
    if actor.staff_role_id == role.id:
        raise RuleError("You cannot change your own role.")
    current = permissions.rights_of(UserRole.AGENT, role)
    if permissions.missing_rights(actor, current, role.ticket_scope):
        raise RuleError("You cannot change a role that has rights you do not have.")


def create_role(db: Session, actor: User, data: RoleCreate) -> StaffRole:
    rights = _rights(data.permissions)
    permissions.ensure_within(actor, rights, data.ticket_scope)
    _ensure_name_free(db, data.name)
    role = StaffRole(
        name=data.name,
        description=data.description,
        ticket_scope=data.ticket_scope,
        permissions=permissions.to_stored(rights),
    )
    with unique_or_raise(db, ConflictError(NAME_TAKEN)):
        db.add(role)
    return role


def update_role(
    db: Session, actor: User, role_id: uuid.UUID, data: RoleUpdate
) -> StaffRole:
    role = get_role(db, role_id)
    _ensure_can_manage(actor, role)
    if data.name is not None:
        _ensure_name_free(db, data.name, role.id)
    rights = (
        _rights(data.permissions)
        if data.permissions is not None
        else permissions.rights_of(UserRole.AGENT, role)
    )
    scope = data.ticket_scope or role.ticket_scope
    permissions.ensure_within(actor, rights, scope)
    with unique_or_raise(db, ConflictError(NAME_TAKEN)):
        if data.name is not None:
            role.name = data.name
        if data.description is not None:
            role.description = data.description
        role.ticket_scope = scope
        role.permissions = permissions.to_stored(rights)
    return role


def delete_role(db: Session, actor: User, role_id: uuid.UUID) -> None:
    role = get_role(db, role_id)
    _ensure_can_manage(actor, role)
    people = people_with(db, role.id)
    if people:
        who = "1 person has" if people == 1 else f"{people} people have"
        raise ConflictError(f"{who} this role. Give them another role first.")
    db.delete(role)
    db.flush()
