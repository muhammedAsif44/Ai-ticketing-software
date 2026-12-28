"""Working time. Due dates count only business hours, in the company's zone."""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import BusinessHours

# Ten years of days: a schedule with any working time ends long before this.
_MAX_DAYS = 3660


@dataclass(frozen=True)
class Schedule:
    timezone: ZoneInfo
    work_days: frozenset[int]  # 1 is Monday ... 7 is Sunday
    day_start: time
    day_end: time


DEFAULT_SCHEDULE = Schedule(
    ZoneInfo("Asia/Kolkata"), frozenset({1, 2, 3, 4, 5}), time(9), time(18)
)


def add_business_hours(start: datetime, hours: float, schedule: Schedule) -> datetime:
    """`start` plus `hours` of working time, as a UTC time.

    Works in local time, so a clock change keeps the working day at the
    same local hours.
    """
    remaining = timedelta(hours=hours)
    zone = schedule.timezone
    current = start.astimezone(zone)
    for _ in range(_MAX_DAYS):
        day = current.date()
        if day.isoweekday() in schedule.work_days:
            opens = datetime.combine(day, schedule.day_start, tzinfo=zone)
            closes = datetime.combine(day, schedule.day_end, tzinfo=zone)
            current = max(current, opens)
            if current < closes:
                available = closes - current
                if remaining <= available:
                    return (current + remaining).astimezone(UTC)
                remaining -= available
        current = datetime.combine(
            day + timedelta(days=1), schedule.day_start, tzinfo=zone
        )
    raise ValueError("The schedule has no working time.")


def load_schedule(db: Session) -> Schedule:
    row = db.get(BusinessHours, 1)
    if row is None:
        return DEFAULT_SCHEDULE
    return Schedule(
        ZoneInfo(row.timezone),
        frozenset(int(day) for day in row.work_days),
        row.day_start,
        row.day_end,
    )
