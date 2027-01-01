"""Departments, locations and teams. No HTTP code here.

The three lists behave the same (unique name, deactivate instead of delete),
so one set of functions serves all of them. Teams also have members. The
ticket lists in app/services/catalogue.py use the same functions for one entry.
"""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models import (
    Category,
    Department,
    IssueType,
    Location,
    NamedRecord,
    Service,
    Subcategory,
    Team,
    TeamMember,
    User,
)
from app.models.enums import UserRole
from app.schemas.common import ListParams, Page
from app.schemas.directory import (
    EntryCreate,
    EntryOut,
    EntryUpdate,
    Option,
    OrganisationOptions,
    TeamDetail,
    TeamMemberOut,
    TeamOut,
)
from app.services import permissions
from app.services.errors import ConflictError, NotFoundError, RuleError
from app.services.paging import matches, paginate, with_status
from app.services.unique import unique_or_raise

# The word used in messages, per table.
LABELS: dict[type[NamedRecord], str] = {
    Department: "department",
    Location: "location",
    Team: "team",
    Category: "category",
    Subcategory: "subcategory",
    Service: "service",
    IssueType: "issue type",
}
REQUESTERS_NOT_ALLOWED = "Requesters cannot join a support team."
ALREADY_MEMBER = "This person is already on the team."


# --- Response shapes ---


def _people_counts(
    db: Session, model: type[NamedRecord], ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    column: InstrumentedAttribute[uuid.UUID] | InstrumentedAttribute[uuid.UUID | None]
    if model is Team:
        column = TeamMember.team_id
    elif model is Department:
        column = User.department_id
    else:
        column = User.location_id
    rows = db.execute(
        select(column, func.count()).where(column.in_(ids)).group_by(column)
    ).all()
    return {row[0]: row[1] for row in rows}


def _out(record: NamedRecord, people: int) -> EntryOut:
    entry = EntryOut(
        id=record.id,
        name=record.name,
        is_active=record.is_active,
        people=people,
        created_at=record.created_at,
    )
    if isinstance(record, Team):
        return TeamOut(**entry.model_dump(), description=record.description)
    return entry


def entries_out[M: NamedRecord](
    db: Session, model: type[M], records: Sequence[M]
) -> list[EntryOut]:
    counts = _people_counts(db, model, [r.id for r in records])
    return [_out(r, counts.get(r.id, 0)) for r in records]


def entry_out(db: Session, record: NamedRecord) -> EntryOut:
    return entries_out(db, type(record), [record])[0]


def team_detail(team: Team) -> TeamDetail:
    members = sorted(team.members, key=lambda u: u.full_name.lower())
    return TeamDetail(
        id=team.id,
        name=team.name,
        description=team.description,
        is_active=team.is_active,
        people=len(members),
        created_at=team.created_at,
        members=[
            TeamMemberOut(
                id=u.id,
                full_name=u.full_name,
                email=u.email,
                role_label=permissions.role_label(u),
                is_active=u.is_active,
            )
            for u in members
        ],
    )


# --- Entries ---


def list_entries[M: NamedRecord](
    db: Session, model: type[M], params: ListParams
) -> Page[EntryOut]:
    query = with_status(select(model), model.is_active, params.status)
    if params.search:
        query = query.where(matches(model.name, params.search))
    query = query.order_by(func.lower(model.name), model.id)
    rows, total = paginate(db, query, params)
    return Page(
        items=entries_out(db, model, rows),
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


def get_entry[M: NamedRecord](db: Session, model: type[M], entry_id: uuid.UUID) -> M:
    record = db.get(model, entry_id)
    if record is None:
        raise NotFoundError(f"{LABELS[model].capitalize()} not found.")
    return record


def active_entry[M: NamedRecord](db: Session, model: type[M], entry_id: uuid.UUID) -> M:
    """An entry someone picked in a form: it must exist and be active."""
    record = get_entry(db, model, entry_id)
    if not record.is_active:
        raise RuleError(f"This {LABELS[model]} is deactivated.")
    return record


def _name_taken(model: type[NamedRecord]) -> ConflictError:
    label = LABELS[model]
    article = "An" if label[0] in "aeiou" else "A"
    return ConflictError(f"{article} {label} with this name already exists.")


def _ensure_name_free(db: Session, record: NamedRecord, name: str) -> None:
    """No other entry of the same list has this name. For a subcategory the
    list is its category."""
    model = type(record)
    query = select(model.id).where(func.lower(model.name) == name.lower())
    if isinstance(record, Subcategory):
        query = query.where(Subcategory.category_id == record.category_id)
    if record.id is not None:  # pyright: ignore[reportUnnecessaryComparison]
        query = query.where(model.id != record.id)
    if db.scalar(query) is not None:
        raise _name_taken(model)


def create_entry[M: NamedRecord](
    db: Session, model: type[M], data: EntryCreate, **extra: Any
) -> M:
    """extra: columns that do not come from the form, such as category_id."""
    # model_dump matches the columns: name, and for teams description.
    record = model(**data.model_dump(), **extra)
    _ensure_name_free(db, record, data.name)
    with unique_or_raise(db, _name_taken(model)):
        db.add(record)
    return record


def update_entry[M: NamedRecord](db: Session, record: M, data: EntryUpdate) -> M:
    changes = data.model_dump(exclude_none=True)
    if changes.get("name", record.name) != record.name:
        _ensure_name_free(db, record, changes["name"])
    with unique_or_raise(db, _name_taken(type(record))):
        for field, value in changes.items():
            setattr(record, field, value)
    return record


# --- Team members ---


def add_member(db: Session, team: Team, user_id: uuid.UUID) -> None:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if user.role == UserRole.CUSTOMER:
        raise RuleError(REQUESTERS_NOT_ALLOWED)
    if not user.is_active:
        raise RuleError("This user is deactivated. Reactivate them first.")
    if db.get(TeamMember, (team.id, user.id)) is not None:
        raise ConflictError(ALREADY_MEMBER)
    with unique_or_raise(db, ConflictError(ALREADY_MEMBER)):
        db.add(TeamMember(team_id=team.id, user_id=user.id))
    db.expire(team, ["members"])


def remove_member(db: Session, team: Team, user_id: uuid.UUID) -> None:
    """Takes the person off the team. Their tickets and history stay."""
    row = db.get(TeamMember, (team.id, user_id))
    if row is None:
        raise NotFoundError("This person is not on the team.")
    db.delete(row)
    db.flush()
    db.expire(team, ["members"])


# --- Pickers ---


def _options(db: Session, model: type[NamedRecord]) -> list[Option]:
    rows = db.execute(
        select(model.id, model.name)
        .where(model.is_active)
        .order_by(func.lower(model.name), model.id)
    ).all()
    return [Option(id=row[0], name=row[1]) for row in rows]


def options(db: Session, user: User) -> OrganisationOptions:
    staff = user.role != UserRole.CUSTOMER
    return OrganisationOptions(
        departments=_options(db, Department),
        locations=_options(db, Location),
        teams=_options(db, Team) if staff else [],
    )
