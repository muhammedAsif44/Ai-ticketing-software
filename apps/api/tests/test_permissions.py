"""What each kind of account may do (app/services/permissions.py)."""

from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.models import StaffRole
from app.models.enums import TicketScope
from app.services import permissions
from app.services.errors import RuleError
from tests.auth_helpers import World


def _role(
    db: Session,
    perms: dict[str, Any],
    scope: TicketScope = TicketScope.TEAM,
    name: str = "Custom",
) -> StaffRole:
    role = StaffRole(name=name, permissions=perms, ticket_scope=scope)
    db.add(role)
    db.flush()
    return role


def test_admin_may_do_everything(world: World) -> None:
    for module in permissions.MODULES:
        for action in module.hints:
            assert permissions.allows(world.admin, module.key, action)


def test_agent_without_custom_role_gets_support_staff_rights(world: World) -> None:
    assert permissions.to_json(permissions.effective(world.agent_a)) == {
        "tickets": ["read", "create", "update", "delete"],
        "internal_notes": ["read", "create"],
        "organisation": ["read"],
        "ticket_setup": ["read"],
        "settings": ["read"],
    }


def test_custom_role_gives_its_rights_plus_read(db: Session, world: World) -> None:
    world.agent_a.staff_role = _role(
        db, {"tickets": ["update"], "organisation": ["create"]}
    )
    assert permissions.to_json(permissions.effective(world.agent_a)) == {
        "tickets": ["read", "update"],
        "organisation": ["read", "create"],
    }
    assert not permissions.allows(world.agent_a, "internal_notes", "read")
    assert not permissions.allows(world.agent_a, "tickets", "delete")


def test_customer_may_only_see_and_raise_tickets(world: World) -> None:
    assert permissions.to_json(permissions.effective(world.customer_a)) == {
        "tickets": ["read", "create"],
    }


def test_actions_a_module_does_not_use_are_refused() -> None:
    with pytest.raises(RuleError, match="Organisation"):
        permissions.normalize({"organisation": ["delete"]})


def test_unknown_modules_are_refused() -> None:
    with pytest.raises(RuleError, match="billing"):
        permissions.normalize({"billing": ["read"]})


def test_cannot_give_rights_you_do_not_have(db: Session, world: World) -> None:
    world.agent_a.staff_role = _role(db, {"roles": ["create"], "tickets": ["read"]})
    with pytest.raises(RuleError, match="Users"):
        permissions.ensure_within(
            world.agent_a, {"users": frozenset({"read", "update"})}, TicketScope.TEAM
        )
    # Rights the agent has are fine.
    permissions.ensure_within(
        world.agent_a, {"tickets": frozenset({"read"})}, TicketScope.TEAM
    )


def test_cannot_give_a_wider_ticket_scope(db: Session, world: World) -> None:
    world.agent_a.staff_role = _role(db, {"roles": ["create"], "tickets": ["read"]})
    with pytest.raises(RuleError, match="all tickets"):
        permissions.ensure_within(
            world.agent_a, {"tickets": frozenset({"read"})}, TicketScope.ALL
        )


def test_only_admins_and_all_scope_roles_see_every_ticket(
    db: Session, world: World
) -> None:
    assert permissions.sees_every_ticket(world.admin)
    assert not permissions.sees_every_ticket(world.agent_a)
    assert not permissions.sees_every_ticket(world.customer_a)
    world.agent_a.staff_role = _role(db, {"tickets": ["read"]}, TicketScope.ALL)
    assert permissions.sees_every_ticket(world.agent_a)


def test_role_labels(db: Session, world: World) -> None:
    assert permissions.role_label(world.admin) == "Admin"
    assert permissions.role_label(world.agent_a) == "Support engineer"
    assert permissions.role_label(world.customer_a) == "Requester"
    world.agent_a.staff_role = _role(db, {"tickets": ["read"]}, name="Team lead")
    assert permissions.role_label(world.agent_a) == "Team lead"
