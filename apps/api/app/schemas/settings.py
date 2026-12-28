from datetime import time
from functools import cache
from typing import Annotated, Self
from zoneinfo import available_timezones

from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models.enums import TicketPriority


@cache
def _zones() -> frozenset[str]:
    return frozenset(available_timezones())


class PriorityTarget(BaseModel):
    priority: TicketPriority
    # Business hours to resolve. Empty means no due date.
    target_hours: Annotated[int, Field(ge=1, le=2000)] | None


class TicketRules(BaseModel):
    """Business hours and the target time per priority, used for due dates."""

    timezone: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
    ]
    # 1 is Monday ... 7 is Sunday.
    work_days: Annotated[
        list[Annotated[int, Field(ge=1, le=7)]], Field(min_length=1, max_length=7)
    ]
    day_start: time
    day_end: time
    targets: list[PriorityTarget]

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value: str) -> str:
        if value not in _zones():
            raise ValueError("Unknown time zone. Use a name such as Asia/Kolkata.")
        return value

    @field_validator("work_days")
    @classmethod
    def sorted_days(cls, value: list[int]) -> list[int]:
        return sorted(set(value))

    @model_validator(mode="after")
    def sensible(self) -> Self:
        if self.day_end <= self.day_start:
            raise ValueError("The working day must end after it starts.")
        priorities = [t.priority for t in self.targets]
        if sorted(priorities) != sorted(TicketPriority):
            raise ValueError("Give exactly one target for each priority.")
        return self
