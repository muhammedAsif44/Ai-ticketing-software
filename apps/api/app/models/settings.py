from datetime import time

from sqlalchemy import CheckConstraint, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, str_enum
from app.models.enums import TicketPriority


class PrioritySetting(Timestamps, Base):
    """Target time to resolve, per priority. One row per priority."""

    __tablename__ = "priority_settings"

    priority: Mapped[TicketPriority] = mapped_column(
        str_enum(TicketPriority, "priority_setting_priority"), primary_key=True
    )
    # In business hours. Empty means no due date (LOW).
    target_hours: Mapped[int | None]

    __table_args__ = (
        CheckConstraint(
            "target_hours IS NULL OR target_hours > 0",
            name="target_hours_positive",
        ),
    )


class BusinessHours(Timestamps, Base):
    """Working time for due dates. Exactly one row, with id 1."""

    __tablename__ = "business_hours"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    # A tz database name such as Asia/Kolkata. Times below are local to it.
    timezone: Mapped[str] = mapped_column(String(64))
    # Weekdays that count: 1 is Monday, 7 is Sunday. "12345" is Monday-Friday.
    work_days: Mapped[str] = mapped_column(String(7))
    day_start: Mapped[time]
    day_end: Mapped[time]

    __table_args__ = (
        CheckConstraint("id = 1", name="single_row"),
        CheckConstraint("day_end > day_start", name="day_ends_after_start"),
        CheckConstraint("work_days ~ '^[1-7]{1,7}$'", name="work_days_are_weekdays"),
    )
