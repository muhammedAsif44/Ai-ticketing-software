import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, StringConstraints

from app.schemas.text import OneLine


def _empty_to_none(value: str | None) -> str | None:
    return value or None


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    OneLine,
]
# Optional text: "" and spaces are stored as empty (NULL).
Phone = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)] | None,
    AfterValidator(_empty_to_none),
]
JobTitle = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None,
    AfterValidator(_empty_to_none),
]


class CustomerCreate(BaseModel):
    name: Name


class CustomerUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    name: Name | None = None
    is_active: bool | None = None


class CustomerOut(BaseModel):
    id: uuid.UUID
    name: str
    is_active: bool
    contact_count: int
    project_count: int
    created_at: datetime


class ContactCreate(BaseModel):
    email: EmailStr
    full_name: Name
    phone: Phone = None
    job_title: JobTitle = None


class ContactUpdate(BaseModel):
    """Only the fields that are sent are changed. Send null to clear phone."""

    full_name: Name | None = None
    phone: Phone = None
    job_title: JobTitle = None
    is_active: bool | None = None


class ContactOut(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    job_title: str | None
    is_active: bool
    # False until the person accepts the invite and sets a password.
    has_password: bool
    last_login_at: datetime | None
