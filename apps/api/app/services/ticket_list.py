"""The ticket list: filters, views, search, sorting, paging, dashboard counts.

Every query starts from access.visible_tickets, so a person only ever sees
or counts tickets they may open. Search reads the title and description
only (never messages), so it cannot reveal internal notes.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, Select, case, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core import clock
from app.models import Tag, Ticket, User
from app.models.enums import (
    Level,
    RequestType,
    TicketPriority,
    TicketStatus,
    UserRole,
)
from app.schemas.catalogue import CatalogueRef
from app.schemas.common import Page
from app.schemas.ticket import PersonRef, TicketCounts, TicketListItem
from app.services.access import visible_tickets
from app.services.business_hours import load_schedule
from app.services.paging import matches
from app.services.ticket_number import matches_number
from app.services.ticket_status import DONE

View = Literal["all", "open", "mine", "unassigned", "overdue"]
Sort = Literal["-updated", "-created", "created", "priority", "due", "-number"]


@dataclass
class TicketFilters:
    search: str = ""
    view: View = "all"
    status: list[TicketStatus] = field(default_factory=list[TicketStatus])
    priority: list[TicketPriority] = field(default_factory=list[TicketPriority])
    request_type: list[RequestType] = field(default_factory=list[RequestType])
    category_id: uuid.UUID | None = None
    # Only tickets without a category.
    uncategorised: bool = False
    subcategory_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    issue_type_id: uuid.UUID | None = None
    # These two are for staff; ignored for requesters.
    impact: Level | None = None
    urgency: Level | None = None
    team_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None
    tag: str = ""
    sort: Sort = "-updated"


_RANK = case(
    {
        TicketPriority.CRITICAL: 1,
        TicketPriority.HIGH: 2,
        TicketPriority.MEDIUM: 3,
        TicketPriority.LOW: 4,
    },
    value=Ticket.priority,
)

_ORDER = {
    "-updated": (Ticket.updated_at.desc(),),
    "-created": (Ticket.created_at.desc(),),
    "created": (Ticket.created_at.asc(),),
    "priority": (_RANK.asc(), Ticket.updated_at.desc()),
    "due": (Ticket.due_at.asc().nulls_last(), _RANK.asc()),
    "-number": (Ticket.number.desc(),),
}


def _open() -> ColumnElement[bool]:
    return Ticket.status.not_in(DONE)


def _mine(user: User) -> ColumnElement[bool]:
    if user.role == UserRole.CUSTOMER:
        return Ticket.created_by_id == user.id
    return or_(Ticket.owner_id == user.id, Ticket.assignees.any(User.id == user.id))


def _search(text: str) -> ColumnElement[bool]:
    """Ticket number (1045, IT-2026-1045 or TKT-1045), whole words, or part of
    the title."""
    words = text.strip()
    conditions: list[ColumnElement[bool]] = [
        Ticket.search_vector.bool_op("@@")(func.websearch_to_tsquery("english", words)),
        matches(Ticket.title, words),
    ]
    by_number = matches_number(words)
    if by_number is not None:
        conditions.append(by_number)
    return or_(*conditions)


def filtered(user: User, f: TicketFilters) -> Select[tuple[Ticket]]:
    query = visible_tickets(user)
    if f.status:
        query = query.where(Ticket.status.in_(f.status))
    if f.priority:
        query = query.where(Ticket.priority.in_(f.priority))
    if f.request_type:
        query = query.where(Ticket.request_type.in_(f.request_type))
    if f.uncategorised:
        query = query.where(Ticket.category_id.is_(None))
    for column, wanted in (
        (Ticket.category_id, f.category_id),
        (Ticket.subcategory_id, f.subcategory_id),
        (Ticket.service_id, f.service_id),
        (Ticket.issue_type_id, f.issue_type_id),
    ):
        if wanted:
            query = query.where(column == wanted)
    if user.role != UserRole.CUSTOMER:
        if f.impact:
            query = query.where(Ticket.impact == f.impact)
        if f.urgency:
            query = query.where(Ticket.urgency == f.urgency)
    if f.team_id:
        query = query.where(Ticket.team_id == f.team_id)
    if f.department_id:
        query = query.where(Ticket.department_id == f.department_id)
    if f.owner_id:
        query = query.where(Ticket.owner_id == f.owner_id)
    if f.tag.strip() and user.role != UserRole.CUSTOMER:
        tag = f.tag.strip().lower()
        query = query.where(Ticket.tags.any(func.lower(Tag.name) == tag))
    if f.search.strip():
        query = query.where(_search(f.search))
    match f.view:
        case "open":
            query = query.where(_open())
        case "mine":
            query = query.where(_open(), _mine(user))
        case "unassigned":
            query = query.where(_open(), Ticket.owner_id.is_(None))
        case "overdue":
            query = query.where(_open(), Ticket.due_at < clock.utcnow())
        case "all":
            pass
    return query


def _item(ticket: Ticket, now: datetime) -> TicketListItem:
    owner = ticket.owner
    return TicketListItem(
        id=ticket.id,
        number=ticket.display_number,
        title=ticket.title,
        status=ticket.status,
        priority=ticket.priority,
        request_type=ticket.request_type,
        category=None
        if ticket.category is None
        else CatalogueRef.model_validate(ticket.category),
        team_name=None if ticket.team is None else ticket.team.name,
        department_name=None if ticket.department is None else ticket.department.name,
        requester_name=ticket.created_by.full_name,
        owner=None
        if owner is None
        else PersonRef(id=owner.id, full_name=owner.full_name),
        due_at=ticket.due_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        is_overdue=(
            ticket.due_at is not None
            and ticket.status not in DONE
            and ticket.due_at < now
        ),
    )


def list_tickets(
    db: Session, user: User, f: TicketFilters, page: int, page_size: int
) -> Page[TicketListItem]:
    """One page. Count, rows (with their names joined), owners: no N+1."""
    query = filtered(user, f)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.scalars(
        query.options(
            joinedload(Ticket.category),
            joinedload(Ticket.team),
            joinedload(Ticket.department),
            joinedload(Ticket.created_by),
            selectinload(Ticket.owner),
        )
        .order_by(*_ORDER[f.sort], Ticket.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).unique()
    now = clock.utcnow()
    return Page[TicketListItem](
        items=[_item(t, now) for t in rows],
        total=total or 0,
        page=page,
        page_size=page_size,
    )


def week_start(db: Session, now: datetime) -> datetime:
    """Monday 00:00 of this week in the support team's time zone, as UTC."""
    zone = load_schedule(db).timezone
    local = now.astimezone(zone)
    monday = local.date() - timedelta(days=local.weekday())
    return datetime.combine(monday, time(0), tzinfo=zone)


def counts(db: Session, user: User) -> TicketCounts:
    """All dashboard numbers in one query."""
    now = clock.utcnow()
    since = week_start(db, now)
    open_ = _open()
    row = db.execute(
        visible_tickets(user).with_only_columns(
            func.count().filter(open_),
            func.count().filter(open_, Ticket.owner_id.is_(None)),
            func.count().filter(open_, Ticket.due_at < now),
            func.count().filter(Ticket.resolved_at >= since),
            func.count().filter(open_, _mine(user)),
        )
    ).one()
    return TicketCounts(
        open=row[0],
        unassigned=row[1],
        overdue=row[2],
        resolved_this_week=row[3],
        mine=row[4],
    )
