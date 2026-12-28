import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, StringConstraints

from app.models.enums import UserRole
from app.schemas.customer import Name


def _empty_to_none(value: str | None) -> str | None:
    return value or None


Description = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None,
    AfterValidator(_empty_to_none),
]


class ProjectCreate(BaseModel):
    customer_id: uuid.UUID
    name: Name
    description: Description = None


class ProjectUpdate(BaseModel):
    """Only the fields that are sent are changed. Send null to clear description."""

    name: Name | None = None
    description: Description = None
    is_active: bool | None = None


class TeamMember(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    role: UserRole
    # "Admin", "Support staff" or a custom role's name.
    role_label: str
    is_active: bool


class ProjectOut(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    name: str
    description: str | None
    is_active: bool
    member_count: int
    created_at: datetime


class ProjectDetail(ProjectOut):
    members: list[TeamMember]


class MemberAdd(BaseModel):
    user_id: uuid.UUID
