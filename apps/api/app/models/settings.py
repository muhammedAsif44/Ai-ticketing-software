from sqlalchemy import CheckConstraint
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
