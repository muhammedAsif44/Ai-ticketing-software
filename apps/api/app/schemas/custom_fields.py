"""Rules for tickets.custom_fields (a JSONB column).

The database accepts any JSON, so every write must go through this model first.
Allowed: up to 50 fields, keys like "order_id", simple values only (no nesting).
"""

from typing import Annotated

from pydantic import Field, RootModel, StringConstraints

FieldKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,49}$")]
FieldValue = (
    Annotated[str, StringConstraints(max_length=1000)] | int | float | bool | None
)


class CustomFields(RootModel[dict[FieldKey, FieldValue]]):
    root: dict[FieldKey, FieldValue] = Field(default_factory=dict, max_length=50)
