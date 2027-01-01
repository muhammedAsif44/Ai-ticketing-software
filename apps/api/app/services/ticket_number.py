"""Ticket numbers as people type them: 1045, IT-2026-1045 or the old TKT-1045.

`number` alone identifies a ticket. The prefix and the year are for reading.
"""

import re
from datetime import datetime

from sqlalchemy import ColumnElement, and_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Ticket
from app.services.business_hours import load_schedule

OLD_PREFIX = "TKT"  # on emails sent before the year was added


def year_of(db: Session, moment: datetime) -> int:
    """The calendar year at this moment for the support team."""
    return moment.astimezone(load_schedule(db).timezone).year


def matches_number(text: str) -> ColumnElement[bool] | None:
    """A condition for the ticket with this number, or None if the text is not
    a ticket number. A wrong year finds nothing."""
    prefixes = f"{get_settings().ticket_prefix}|{OLD_PREFIX}"
    found = re.fullmatch(
        rf"(?:(?:{prefixes})-)?(?:([0-9]{{4}})-)?([0-9]{{1,9}})",
        text.strip(),
        re.IGNORECASE,
    )
    if found is None:
        return None
    year, number = found.groups()
    same_number = Ticket.number == int(number)
    if year is None:
        return same_number
    return and_(same_number, Ticket.number_year == int(year))
