import uuid
from typing import Annotated, Self

from pydantic import BaseModel, EmailStr, StringConstraints, model_validator

from app.models.enums import TicketScope, UserRole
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
    # Set only for customers: the company they belong to.
    customer_id: uuid.UUID | None = None
    # "Admin", "Support staff", "Customer" or a custom role's name.
    role_label: str
    # What this person may do, e.g. {"tickets": ["read", "update"]}.
    permissions: dict[Module, list[Action]]
    # ALL: every project. TEAM: projects they are on. None for customers.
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
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    role: UserRole
    # Required for customers, not allowed for staff.
    customer_id: uuid.UUID | None = None
    # Only with role AGENT: a custom role. Empty means Support staff.
    staff_role_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def customer_matches_role(self) -> Self:
        if self.role == UserRole.CUSTOMER and self.customer_id is None:
            raise ValueError("customer_id is required for a customer user")
        if self.role != UserRole.CUSTOMER and self.customer_id is not None:
            raise ValueError("customer_id is only allowed for customer users")
        if self.staff_role_id is not None and self.role != UserRole.AGENT:
            raise ValueError("staff_role_id is only allowed with role AGENT")
        return self
