"""Due dates count only working time (app/services/business_hours.py)."""

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.services.business_hours import Schedule, add_business_hours

WEEKDAYS = frozenset({1, 2, 3, 4, 5})  # Monday to Friday
KOLKATA = Schedule(ZoneInfo("Asia/Kolkata"), WEEKDAYS, time(9), time(18))


def _at(zone: str, *parts: int) -> datetime:
    year, month, day, hour, minute = parts
    return datetime(year, month, day, hour, minute, tzinfo=ZoneInfo(zone))


# 2027-01-05 is a Tuesday; 2027-01-08 a Friday; 2027-01-09 a Saturday.
@pytest.mark.parametrize(
    ("start", "hours", "expected"),
    [
        ((2027, 1, 5, 10, 0), 3, (2027, 1, 5, 13, 0)),  # inside one day
        ((2027, 1, 5, 10, 0), 8, (2027, 1, 5, 18, 0)),  # ends at closing time
        ((2027, 1, 5, 17, 0), 2, (2027, 1, 6, 10, 0)),  # into the next morning
        ((2027, 1, 8, 17, 0), 2, (2027, 1, 11, 10, 0)),  # Friday evening to Monday
        ((2027, 1, 9, 12, 0), 1, (2027, 1, 11, 10, 0)),  # Saturday to Monday
        ((2027, 1, 5, 7, 0), 1, (2027, 1, 5, 10, 0)),  # before opening
        ((2027, 1, 5, 19, 0), 1, (2027, 1, 6, 10, 0)),  # after closing
        ((2027, 1, 5, 9, 0), 40, (2027, 1, 11, 13, 0)),  # four full days, then 4h
    ],
)
def test_working_time_in_kolkata(
    start: tuple[int, ...], hours: int, expected: tuple[int, ...]
) -> None:
    result = add_business_hours(_at("Asia/Kolkata", *start), hours, KOLKATA)
    assert result == _at("Asia/Kolkata", *expected)
    assert result.tzinfo == UTC


def test_clock_change_keeps_local_working_hours() -> None:
    london = Schedule(ZoneInfo("Europe/London"), WEEKDAYS, time(9), time(18))
    # Clocks go forward on Sunday 2027-03-28. Friday 17:00 GMT + 2h is
    # Monday 10:00 summer time, which is 09:00 UTC.
    result = add_business_hours(_at("Europe/London", 2027, 3, 26, 17, 0), 2, london)
    assert result == datetime(2027, 3, 29, 9, 0, tzinfo=UTC)


def test_only_chosen_days_count() -> None:
    weekend_shop = Schedule(ZoneInfo("UTC"), frozenset({6, 7}), time(10), time(12))
    # Tuesday: the next working time is Saturday 10:00.
    result = add_business_hours(_at("UTC", 2027, 1, 5, 10, 0), 3, weekend_shop)
    assert result == datetime(2027, 1, 10, 11, 0, tzinfo=UTC)  # Sunday 11:00
