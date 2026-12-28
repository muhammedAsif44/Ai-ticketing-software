import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import UserRole
from app.schemas.customer import Name


class UserListItem(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    # False until the person accepts the invite and sets a password.
    has_password: bool
    last_login_at: datetime | None
    # The company, for customer users. None for staff.
    customer_name: str | None


class UserUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    full_name: Name | None = None
    role: UserRole | None = None
    is_active: bool | None = None
