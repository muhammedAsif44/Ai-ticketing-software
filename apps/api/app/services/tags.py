"""Tags: free words on tickets, and the page that tidies them up.

Names are stored in lower case with single spaces, so "Login" and "login " are
the same tag.
"""

import uuid
from typing import Any

from sqlalchemy import delete, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models import ActivityLog, Tag, TicketTag, User
from app.schemas.common import ListParams, Page
from app.schemas.tag import TagOut
from app.services.errors import ConflictError, NotFoundError, RuleError
from app.services.paging import matches
from app.services.unique import unique_or_raise

NAME_TAKEN = "This tag already exists. Merge the two tags instead."


def clean(name: str) -> str:
    return " ".join(name.split()).lower()


# --- On tickets ---


def clean_all(names: list[str]) -> list[str]:
    return sorted({clean(name) for name in names if name.strip()})


def rows_for(db: Session, names: list[str]) -> list[Tag]:
    """Tags by name, adding new ones. Safe when two people add one at once.

    The rows are locked against deletion until this request is saved, so a
    merge or delete at the same moment waits for it.
    """
    if not names:
        return []
    db.execute(
        pg_insert(Tag)
        .values([{"name": name} for name in names])
        .on_conflict_do_nothing()
    )
    return list(
        db.scalars(
            select(Tag)
            .where(func.lower(Tag.name).in_(names))
            .order_by(Tag.id)
            .with_for_update(read=True, key_share=True)
        )
    )


def suggest(db: Session, text: str | None) -> list[str]:
    query = select(Tag.name).order_by(Tag.name).limit(20)
    if text:
        query = query.where(matches(Tag.name, text.strip()))
    return list(db.scalars(query))


# --- Settings page ---


def _out(db: Session, tag: Tag) -> TagOut:
    used = db.scalar(
        select(func.count()).select_from(TicketTag).where(TicketTag.tag_id == tag.id)
    )
    return TagOut(id=tag.id, name=tag.name, tickets=used or 0)


def list_tags(db: Session, params: ListParams) -> Page[TagOut]:
    query = select(Tag.id, Tag.name, func.count(TicketTag.ticket_id)).outerjoin(
        TicketTag, TicketTag.tag_id == Tag.id
    )
    total = select(func.count()).select_from(Tag)
    if params.search:
        wanted = matches(Tag.name, params.search)
        query, total = query.where(wanted), total.where(wanted)
    rows = db.execute(
        query.group_by(Tag.id)
        .order_by(Tag.name, Tag.id)
        .limit(params.page_size)
        .offset(params.offset)
    ).tuples()
    return Page(
        items=[TagOut(id=i, name=name, tickets=used) for i, name, used in rows],
        total=db.scalar(total) or 0,
        page=params.page,
        page_size=params.page_size,
    )


def _locked(db: Session, *ids: uuid.UUID) -> list[Tag]:
    """These tags, in the order asked for, locked until the request is saved.

    Always locked in id order, so two merges cannot wait for each other.
    """
    query = select(Tag).where(Tag.id.in_(ids)).order_by(Tag.id).with_for_update()
    found = {tag.id: tag for tag in db.scalars(query)}
    if len(found) != len(set(ids)):
        raise NotFoundError("Tag not found.")
    return [found[i] for i in ids]


def create(db: Session, name: str) -> TagOut:
    tag = Tag(name=clean(name))
    with unique_or_raise(db, ConflictError("This tag already exists.")):
        db.add(tag)
    return _out(db, tag)


def rename(db: Session, tag_id: uuid.UUID, name: str) -> TagOut:
    [tag] = _locked(db, tag_id)
    with unique_or_raise(db, ConflictError(NAME_TAKEN)):
        tag.name = clean(name)
    return _out(db, tag)


def _take_off_tickets(
    db: Session, user: User, tag: Tag, replacement: Tag | None
) -> None:
    """Remove the tag from every ticket, with a history row on each one."""
    tickets = set(
        db.scalars(select(TicketTag.ticket_id).where(TicketTag.tag_id == tag.id))
    )
    added: set[uuid.UUID] = set()
    if replacement is not None:
        already = db.scalars(
            select(TicketTag.ticket_id).where(TicketTag.tag_id == replacement.id)
        )
        added = tickets - set(already)
    history: list[dict[str, Any]] = [
        {
            "ticket_id": ticket_id,
            "actor_id": user.id,
            "action": "ticket.tags_changed",
            "details": {
                "added": [replacement.name]
                if replacement is not None and ticket_id in added
                else [],
                "removed": [tag.name],
            },
        }
        for ticket_id in tickets
    ]
    if history:
        db.execute(insert(ActivityLog), history)
    if replacement is not None and added:
        db.execute(
            pg_insert(TicketTag).on_conflict_do_nothing(),
            [{"ticket_id": t, "tag_id": replacement.id} for t in added],
        )
    db.execute(delete(TicketTag).where(TicketTag.tag_id == tag.id))
    db.expire_all()  # tickets already loaded still list the old tag


def merge(
    db: Session, user: User, source_id: uuid.UUID, target_id: uuid.UUID
) -> TagOut:
    """Move every ticket from one tag to another, then delete the first."""
    if source_id == target_id:
        raise RuleError("Choose another tag to merge into.")
    source, target = _locked(db, source_id, target_id)
    _take_off_tickets(db, user, source, target)
    db.delete(source)
    db.flush()
    return _out(db, target)


def remove(db: Session, user: User, tag_id: uuid.UUID) -> None:
    [tag] = _locked(db, tag_id)
    _take_off_tickets(db, user, tag, None)
    db.delete(tag)
    db.flush()
