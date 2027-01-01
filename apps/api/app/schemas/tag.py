import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

TagName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
Tags = Annotated[list[TagName], Field(max_length=10)]


class TagOut(BaseModel):
    id: uuid.UUID
    name: str
    # How many tickets have it.
    tickets: int


class TagIn(BaseModel):
    name: TagName


class TagMerge(BaseModel):
    target_id: uuid.UUID
