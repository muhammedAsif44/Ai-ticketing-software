import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.models.enums import TicketScope
from app.schemas.text import OneLine
from app.services.permissions import Action, Module

RoleName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=60),
    OneLine,
]
RoleDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=300)
]
Rights = dict[Module, list[Action]]


class RoleCreate(BaseModel):
    name: RoleName
    description: RoleDescription = ""
    ticket_scope: TicketScope = TicketScope.TEAM
    permissions: Rights


class RoleUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    name: RoleName | None = None
    description: RoleDescription | None = None
    ticket_scope: TicketScope | None = None
    permissions: Rights | None = None


class RoleOut(BaseModel):
    # Empty for the built-in roles, which live in code.
    id: uuid.UUID | None
    kind: Literal["admin", "support", "customer", "custom"]
    name: str
    description: str
    # Empty for Customer: customers see their own company's tickets.
    ticket_scope: TicketScope | None
    permissions: Rights
    # Everyone with this role, including deactivated accounts.
    people: int


class ActionOut(BaseModel):
    action: Action
    hint: str


class ModuleOut(BaseModel):
    key: Module
    label: str
    actions: list[ActionOut]


class RolesOverview(BaseModel):
    """Everything the roles page needs: the rights table and every role."""

    modules: list[ModuleOut]
    roles: list[RoleOut]
