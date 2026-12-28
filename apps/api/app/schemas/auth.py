import uuid
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints, model_validator

from app.models.enums import UserRole

# Long enough to be safe, short enough that hashing cannot be abused.
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
OneTimeToken = Annotated[str, StringConstraints(min_length=20, max_length=200)]


class LoginRequest(BaseModel):
    email: EmailStr
    # No length rule at login beyond the maximum: old passwords must still work.
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class CurrentUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    # Set only for customers: the company they belong to.
    customer_id: uuid.UUID | None = None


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

    @model_validator(mode="after")
    def customer_matches_role(self) -> Self:
        if self.role == UserRole.CUSTOMER and self.customer_id is None:
            raise ValueError("customer_id is required for a customer user")
        if self.role != UserRole.CUSTOMER and self.customer_id is not None:
            raise ValueError("customer_id is only allowed for customer users")
        return self
