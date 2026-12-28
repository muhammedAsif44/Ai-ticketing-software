"""Editable ticket rules: business hours and target time per priority."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BusinessHours, PrioritySetting
from app.models.enums import TicketPriority
from app.schemas.settings import PriorityTarget, TicketRules
from app.services.business_hours import (
    DEFAULT_SCHEDULE,
    add_business_hours,
    load_schedule,
)


def _hours_row(db: Session) -> BusinessHours:
    row = db.get(BusinessHours, 1)
    if row is None:  # the migration adds it; this only guards a deleted row
        row = BusinessHours(
            id=1,
            timezone=DEFAULT_SCHEDULE.timezone.key,
            work_days="12345",
            day_start=DEFAULT_SCHEDULE.day_start,
            day_end=DEFAULT_SCHEDULE.day_end,
        )
        db.add(row)
    return row


def get_rules(db: Session) -> TicketRules:
    row = _hours_row(db)
    targets = {s.priority: s.target_hours for s in db.scalars(select(PrioritySetting))}
    return TicketRules(
        timezone=row.timezone,
        work_days=sorted(int(day) for day in row.work_days),
        day_start=row.day_start,
        day_end=row.day_end,
        targets=[
            PriorityTarget(priority=p, target_hours=targets.get(p))
            for p in TicketPriority
        ],
    )


def update_rules(db: Session, data: TicketRules) -> TicketRules:
    """New rules apply to new tickets and to later priority changes."""
    row = _hours_row(db)
    row.timezone = data.timezone
    row.work_days = "".join(str(day) for day in data.work_days)
    row.day_start = data.day_start
    row.day_end = data.day_end
    for target in data.targets:
        setting = db.get(PrioritySetting, target.priority)
        if setting is None:
            setting = PrioritySetting(priority=target.priority)
            db.add(setting)
        setting.target_hours = target.target_hours
    db.flush()
    return get_rules(db)


def due_for(db: Session, priority: TicketPriority, start: datetime) -> datetime | None:
    """When a ticket of this priority is due, or None (no target)."""
    setting = db.get(PrioritySetting, priority)
    if setting is None or setting.target_hours is None:
        return None
    return add_business_hours(start, setting.target_hours, load_schedule(db))
