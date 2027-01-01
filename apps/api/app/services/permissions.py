"""What each account may do: a table of areas (modules) and actions.

Three built-in roles live here in code and cannot be changed, so nobody can
lock everyone out:
- Admin: everything.
- Support engineer: the default for AGENT accounts without a custom role.
- Requester: fixed. May see and raise their own tickets, and reply. Stored as
  CUSTOMER.

Custom roles (table staff_roles) are for staff only. Each has its own rights
and a ticket scope: TEAM (the person's teams) or ALL (every ticket).

Rights say what someone may do. Which rows they see is decided separately,
in app/services/access.py.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal, cast

from app.models import StaffRole, User
from app.models.enums import TicketScope, UserRole
from app.services.errors import RuleError

Module = Literal[
    "tickets",
    "internal_notes",
    "organisation",
    "ticket_setup",
    "users",
    "roles",
    "settings",
]
Action = Literal["read", "create", "update", "delete"]
# The rights someone has: area -> actions. An area with no actions is left out.
Perms = Mapping[Module, frozenset[Action]]

ACTIONS: tuple[Action, ...] = ("read", "create", "update", "delete")
_WORDS: dict[Action, str] = {
    "read": "see",
    "create": "add",
    "update": "edit",
    "delete": "delete",
}


@dataclass(frozen=True)
class ModuleInfo:
    key: Module
    label: str
    # Only the actions this area uses, each with what it allows.
    hints: Mapping[Action, str]


MODULES: tuple[ModuleInfo, ...] = (
    ModuleInfo(
        "tickets",
        "Tickets",
        {
            "read": "See tickets",
            "create": "Raise tickets and reply",
            "update": "Edit, assign and change status",
            "delete": "Merge duplicate tickets",
        },
    ),
    ModuleInfo(
        "internal_notes",
        "Internal notes",
        {
            "read": "See internal notes and their files",
            "create": "Write internal notes",
        },
    ),
    ModuleInfo(
        "organisation",
        "Organisation",
        {
            "read": "See departments, locations and teams",
            "create": "Add departments, locations and teams",
            "update": "Edit them and change team members",
        },
    ),
    ModuleInfo(
        "ticket_setup",
        "Ticket setup",
        {
            "read": "See categories, services, issue types and tags",
            "create": "Add categories, services, issue types and tags",
            "update": "Edit and deactivate them, rename and merge tags",
            "delete": "Delete unused entries, and tags",
        },
    ),
    ModuleInfo(
        "users",
        "Users",
        {
            "read": "See users",
            "create": "Invite people",
            "update": "Edit, change role and deactivate",
        },
    ),
    ModuleInfo(
        "roles",
        "Roles",
        {
            "read": "See roles",
            "create": "Create roles",
            "update": "Edit roles",
            "delete": "Delete roles",
        },
    ),
    ModuleInfo(
        "settings",
        "Settings",
        {
            "read": "See ticket rules, business hours and the priority matrix",
            "update": "Change ticket rules, business hours, the priority matrix "
            "and shared saved replies",
        },
    ),
)
_BY_KEY: dict[str, ModuleInfo] = {module.key: module for module in MODULES}

ALL_RIGHTS: Perms = {module.key: frozenset(module.hints) for module in MODULES}
SUPPORT_STAFF: Perms = {
    "tickets": frozenset(("read", "create", "update", "delete")),
    "internal_notes": frozenset(("read", "create")),
    "organisation": frozenset(("read",)),
    "ticket_setup": frozenset(("read",)),
    "settings": frozenset(("read",)),
}
CUSTOMER: Perms = {"tickets": frozenset(("read", "create"))}

ADMIN_NAME = "Admin"
SUPPORT_NAME = "Support engineer"
CUSTOMER_NAME = "Requester"
RESERVED_NAMES = {ADMIN_NAME.lower(), SUPPORT_NAME.lower(), CUSTOMER_NAME.lower()}


def _action(module: ModuleInfo, name: str) -> Action:
    for action in module.hints:
        if action == name:
            return action
    raise RuleError(f'{module.label} has no "{name}" right.')


def normalize(raw: Mapping[Any, Iterable[str]]) -> dict[Module, frozenset[Action]]:
    """Check rights a person sent, and add "see" wherever any right is given.

    Raises RuleError for an unknown area or an action the area does not use.
    """
    result: dict[Module, frozenset[Action]] = {}
    for key, names in raw.items():
        module = _BY_KEY.get(key)
        if module is None:
            raise RuleError(f"Unknown permission area: {key}.")
        granted: set[Action] = {_action(module, name) for name in names}
        if granted:
            granted.add("read")
            result[module.key] = frozenset(granted)
    return result


def _stored(raw: Mapping[str, Any]) -> Perms:
    """Rights saved on a custom role. Anything no longer known is ignored."""
    result: dict[Module, frozenset[Action]] = {}
    for module in MODULES:
        value = raw.get(module.key)
        if not isinstance(value, list):
            continue
        names = {str(item) for item in cast(list[object], value)}
        granted: set[Action] = {a for a in module.hints if a in names}
        if granted:
            granted.add("read")
            result[module.key] = frozenset(granted)
    return result


def to_json(perms: Perms) -> dict[Module, list[Action]]:
    """Rights in a fixed order, for storing and for API answers."""
    return {
        module.key: [a for a in ACTIONS if a in perms[module.key]]
        for module in MODULES
        if perms.get(module.key)
    }


def to_stored(perms: Perms) -> dict[str, Any]:
    """Rights as saved in staff_roles.permissions (JSONB)."""
    return {key: actions for key, actions in to_json(perms).items()}


def rights_of(role: UserRole, staff_role: StaffRole | None) -> Perms:
    match role:
        case UserRole.ADMIN:
            return ALL_RIGHTS
        case UserRole.CUSTOMER:
            return CUSTOMER
        case UserRole.AGENT:
            if staff_role is None:
                return SUPPORT_STAFF
            return _stored(staff_role.permissions)


def scope_of(role: UserRole, staff_role: StaffRole | None) -> TicketScope | None:
    """Which tickets a person sees. None for requesters: only their own."""
    match role:
        case UserRole.ADMIN:
            return TicketScope.ALL
        case UserRole.CUSTOMER:
            return None
        case UserRole.AGENT:
            return TicketScope.TEAM if staff_role is None else staff_role.ticket_scope


def label_of(role: UserRole, staff_role: StaffRole | None) -> str:
    match role:
        case UserRole.ADMIN:
            return ADMIN_NAME
        case UserRole.CUSTOMER:
            return CUSTOMER_NAME
        case UserRole.AGENT:
            return SUPPORT_NAME if staff_role is None else staff_role.name


def effective(user: User) -> Perms:
    return rights_of(user.role, user.staff_role)


def allows(user: User, module: Module, action: Action) -> bool:
    return action in effective(user).get(module, frozenset())


def reads_notes(user: User) -> bool:
    """Staff with the right to see internal notes. Never a customer."""
    return user.role != UserRole.CUSTOMER and allows(user, "internal_notes", "read")


def sees_every_ticket(user: User) -> bool:
    return scope_of(user.role, user.staff_role) == TicketScope.ALL


def role_label(user: User) -> str:
    return label_of(user.role, user.staff_role)


def missing_rights(actor: User, perms: Perms, scope: TicketScope | None) -> list[str]:
    """Rights in `perms` (and a wider ticket scope) that `actor` lacks."""
    have = effective(actor)
    missing: list[str] = []
    for module in MODULES:
        wanted = perms.get(module.key, frozenset())
        owned = have.get(module.key, frozenset())
        lacking = [_WORDS[a] for a in ACTIONS if a in wanted and a not in owned]
        if lacking:
            missing.append(f"{module.label} ({', '.join(lacking)})")
    if scope == TicketScope.ALL and not sees_every_ticket(actor):
        missing.append("all tickets")
    return missing


def ensure_within(actor: User, perms: Perms, scope: TicketScope | None) -> None:
    """Nobody can give rights they do not have themselves."""
    missing = missing_rights(actor, perms, scope)
    if missing:
        raise RuleError(
            f"You cannot give rights you do not have: {'; '.join(missing)}."
        )
