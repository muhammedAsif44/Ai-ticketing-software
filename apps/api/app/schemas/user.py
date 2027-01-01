import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, model_validator

from app.models.enums import UserRole
from app.schemas.text import Name


class UserListItem(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    # A custom role, for AGENT accounts. None means Support engineer.
    staff_role_id: uuid.UUID | None
    # "Admin", "Support engineer", "Requester" or the custom role's name.
    role_label: str
    is_active: bool
    # False until the person accepts the invite and sets a password.
    has_password: bool
    last_login_at: datetime | None
    department_id: uuid.UUID | None
    department_name: str | None
    location_id: uuid.UUID | None
    location_name: str | None


class UserUpdate(BaseModel):
    """Only the fields that are sent are changed.

    To change someone's role send `role`, and with AGENT also
    `staff_role_id` (empty means Support engineer). Send null to clear a
    department or location.
    """

    full_name: Name | None = None
    role: UserRole | None = None
    staff_role_id: uuid.UUID | None = None
    is_active: bool | None = None
    department_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def staff_role_needs_agent(self) -> Self:
        if self.staff_role_id is not None and self.role != UserRole.AGENT:
            raise ValueError("staff_role_id is only allowed with role AGENT")
        return self


class RoleOption(BaseModel):
    """One choice in the user form's role picker."""

    role: UserRole
    staff_role_id: uuid.UUID | None
    name: str
    description: str
