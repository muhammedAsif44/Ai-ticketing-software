"""Shapes shared by every list endpoint."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

# active: only active rows (the default). inactive: only deactivated. all: both.
StatusFilter = Literal["active", "inactive", "all"]


class ListParams(BaseModel):
    """Query string of a list: ?page=1&page_size=20&search=acme&status=active"""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    search: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = (
        ""
    )
    status: StatusFilter = "active"

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page[T](BaseModel):
    """One page of a list, plus the total so the screen can show page numbers."""

    items: list[T]
    total: int
    page: int
    page_size: int
