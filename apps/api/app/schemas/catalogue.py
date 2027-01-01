"""Categories, subcategories, services and issue types."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.directory import EntryCreate, EntryUpdate
from app.schemas.text import Name

# Lower numbers come first; equal numbers are sorted by name.
SortOrder = Annotated[int, Field(ge=0, le=9999)]


class CatalogueEntryCreate(EntryCreate):
    name_ar: Name
    sort_order: SortOrder = 0


class CatalogueEntryUpdate(EntryUpdate):
    name_ar: Name | None = None
    sort_order: SortOrder | None = None


class CatalogueRef(BaseModel):
    """An entry in both languages. The screen picks the one to show."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    name_ar: str


class CatalogueEntryOut(CatalogueRef):
    sort_order: int
    is_active: bool
    # Tickets that use it. Above zero: it can be deactivated, not deleted.
    tickets: int
    created_at: datetime


class CatalogueOption(CatalogueRef):
    is_active: bool


class CategoryOption(CatalogueOption):
    subcategories: list[CatalogueOption]


class TicketOptions(BaseModel):
    """Choices for ticket forms and filters. Requesters get active ones only."""

    categories: list[CategoryOption]
    services: list[CatalogueOption]
    issue_types: list[CatalogueOption]
