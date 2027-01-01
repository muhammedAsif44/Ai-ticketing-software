"""Categories, subcategories, services and issue types. No HTTP code here.

Names, activation and lookups work like departments, so those functions come
from app/services/directory.py. This file adds what is different: an order,
deleting unused entries, and the rules for choosing entries on a ticket.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session, selectinload

from app.models import (
    CatalogueEntry,
    Category,
    IssueType,
    Service,
    Subcategory,
    Ticket,
    User,
)
from app.models.enums import RequestType, UserRole
from app.schemas.catalogue import (
    CatalogueEntryOut,
    CatalogueOption,
    CategoryOption,
    TicketOptions,
)
from app.schemas.common import ListParams, Page
from app.schemas.ticket import ClassificationIn
from app.services import directory
from app.services.errors import ConflictError, RuleError
from app.services.paging import matches, paginate, with_status
from app.services.unique import unique_or_raise

# Where tickets point at each list.
_TICKET_COLUMN: dict[type[CatalogueEntry], InstrumentedAttribute[uuid.UUID | None]] = {
    Category: Ticket.category_id,
    Subcategory: Ticket.subcategory_id,
    Service: Ticket.service_id,
    IssueType: Ticket.issue_type_id,
}


# --- Settings pages ---


def entries_out[M: CatalogueEntry](
    db: Session, model: type[M], records: list[M]
) -> list[CatalogueEntryOut]:
    column = _TICKET_COLUMN[model]
    rows = db.execute(
        select(column, func.count())
        .where(column.in_([r.id for r in records]))
        .group_by(column)
    ).all()
    used = {row[0]: row[1] for row in rows}
    return [
        CatalogueEntryOut(
            id=r.id,
            name=r.name,
            name_ar=r.name_ar,
            sort_order=r.sort_order,
            is_active=r.is_active,
            tickets=used.get(r.id, 0),
            created_at=r.created_at,
        )
        for r in records
    ]


def entry_out(db: Session, record: CatalogueEntry) -> CatalogueEntryOut:
    return entries_out(db, type(record), [record])[0]


def list_entries[M: CatalogueEntry](
    db: Session,
    model: type[M],
    params: ListParams,
    *only: ColumnElement[bool],
) -> Page[CatalogueEntryOut]:
    """One page, in list order. only: extra conditions, such as the category."""
    query = with_status(select(model).where(*only), model.is_active, params.status)
    if params.search:
        query = query.where(
            or_(
                matches(model.name, params.search),
                matches(model.name_ar, params.search),
            )
        )
    query = query.order_by(model.sort_order, func.lower(model.name), model.id)
    rows, total = paginate(db, query, params)
    return Page(
        items=entries_out(db, model, rows),
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


def delete_entry(db: Session, record: CatalogueEntry) -> None:
    """Only an unused entry. The database refuses the others, so a ticket that
    starts using it at this very moment is safe too."""
    label = directory.LABELS[type(record)]
    in_use = ConflictError(f"This {label} is in use. Deactivate it instead.")
    with unique_or_raise(db, in_use):
        db.delete(record)


# --- Pickers ---


def options(db: Session, user: User) -> TicketOptions:
    """Staff also get inactive entries, to filter old tickets by them."""
    everything = user.role != UserRole.CUSTOMER

    def load[M: CatalogueEntry](model: type[M]) -> list[M]:
        query = select(model).order_by(
            model.sort_order, func.lower(model.name), model.id
        )
        if not everything:
            query = query.where(model.is_active)
        if model is Category:
            query = query.options(selectinload(Category.subcategories))
        return list(db.scalars(query))

    def option(record: CatalogueEntry) -> CatalogueOption:
        return CatalogueOption.model_validate(record)

    return TicketOptions(
        categories=[
            CategoryOption(
                **option(category).model_dump(),
                subcategories=[
                    option(s)
                    for s in category.subcategories
                    if everything or s.is_active
                ],
            )
            for category in load(Category)
        ],
        services=[option(s) for s in load(Service)],
        issue_types=[option(i) for i in load(IssueType)],
    )


def has_active_category(db: Session) -> bool:
    return db.scalar(select(Category.id).where(Category.is_active).limit(1)) is not None


# --- Choosing entries on a ticket ---


@dataclass(frozen=True)
class Classification:
    """What a ticket is about. Read from a ticket, or chosen for it."""

    request_type: RequestType
    category: Category | None = None
    subcategory: Subcategory | None = None
    service: Service | None = None
    issue_type: IssueType | None = None


# The fields that hold a record, in the order the history shows them.
RECORD_FIELDS = ("category", "subcategory", "service", "issue_type")


def classification_of(ticket: Ticket) -> Classification:
    return Classification(
        request_type=ticket.request_type,
        category=ticket.category,
        subcategory=ticket.subcategory,
        service=ticket.service,
        issue_type=ticket.issue_type,
    )


def _pick[M: CatalogueEntry](
    db: Session, model: type[M], entry_id: uuid.UUID | None, current: M | None
) -> M | None:
    """The chosen entry. It must be active, unless the ticket already has it."""
    if entry_id is None:
        return None
    if current is not None and current.id == entry_id:
        return current
    return directory.active_entry(db, model, entry_id)


def choose(db: Session, data: ClassificationIn, now: Classification) -> Classification:
    """Apply the fields that were sent to what the ticket has now.

    Nothing is saved here. Raises RuleError when the choices do not fit.
    """
    sent = data.model_fields_set
    request_type = data.request_type or now.request_type
    category = (
        _pick(db, Category, data.category_id, now.category)
        if "category_id" in sent
        else now.category
    )
    if "subcategory_id" in sent:
        subcategory = _pick(db, Subcategory, data.subcategory_id, now.subcategory)
    else:  # it belongs to the old category, so it goes when that changes
        subcategory = now.subcategory if category is now.category else None
    if subcategory is not None and (
        category is None or subcategory.category_id != category.id
    ):
        raise RuleError("This subcategory does not belong to the chosen category.")
    service = (
        _pick(db, Service, data.service_id, now.service)
        if "service_id" in sent
        else now.service
    )
    incident = request_type == RequestType.INCIDENT
    if "issue_type_id" in sent:
        issue_type = _pick(db, IssueType, data.issue_type_id, now.issue_type)
        if issue_type is not None and not incident:
            raise RuleError("Only an incident has an issue type.")
    else:
        issue_type = now.issue_type if incident else None
    return Classification(request_type, category, subcategory, service, issue_type)
