import uuid
from typing import Annotated, Self

from pydantic import BaseModel, EmailStr, StringConstraints, model_validator

from app.models.enums import TicketScope, UserRole
from app.schemas.text import Name
from app.services.permissions import Action, Module

# Long enough to be safe, short enough that hashing cannot be abused.
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
OneTimeToken = Annotated[str, StringConstraints(min_length=20, max_length=200)]


class LoginRequest(BaseModel):
    email: EmailStr
    # No length rule at login beyond the maximum: old passwords must still work.
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class CurrentUser(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    department_id: uuid.UUID | None
    location_id: uuid.UUID | None
    # "Admin", "Support engineer", "Requester" or a custom role's name.
    role_label: str
    # What this person may do, e.g. {"tickets": ["read", "update"]}.
    permissions: dict[Module, list[Action]]
    # ALL: every ticket. TEAM: their teams' tickets. None for requesters.
    ticket_scope: TicketScope | None


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: OneTimeToken
    new_password: Password


class InviteAccept(BaseModel):
    token: OneTimeToken
    password: Password


class InviteRequest(BaseModel):
    email: EmailStr
    full_name: Name
    role: UserRole
    department_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    # Only with role AGENT: a custom role. Empty means Support engineer.
    staff_role_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def staff_role_needs_agent(self) -> Self:
        if self.staff_role_id is not None and self.role != UserRole.AGENT:
            raise ValueError("staff_role_id is only allowed with role AGENT")
        return self
