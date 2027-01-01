"""Departments, locations and teams."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.schemas.text import Name

TeamDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500)
]


class EntryCreate(BaseModel):
    name: Name


class EntryUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    name: Name | None = None
    is_active: bool | None = None


class TeamCreate(EntryCreate):
    description: TeamDescription = ""


class TeamUpdate(EntryUpdate):
    description: TeamDescription | None = None


class EntryOut(BaseModel):
    id: uuid.UUID
    name: str
    is_active: bool
    # Users in the department or location, or members of the team.
    people: int
    created_at: datetime


class TeamOut(EntryOut):
    description: str


class TeamMemberOut(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    role_label: str
    is_active: bool


class TeamDetail(TeamOut):
    members: list[TeamMemberOut]


class MemberAdd(BaseModel):
    user_id: uuid.UUID


class Option(BaseModel):
    id: uuid.UUID
    name: str


class OrganisationOptions(BaseModel):
    """Active entries, for the pickers in forms and filters."""

    departments: list[Option]
    locations: list[Option]
    # Empty for requesters.
    teams: list[Option]
