"""Tickets: create, edit, assign, status, merge. No HTTP code here.

Every change writes a history row in the same transaction
(app/services/activity.py). Status rules live in app/services/ticket_status.py.
"""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.models import (
    Attachment,
    Customer,
    Message,
    Project,
    ProjectMember,
    Rating,
    Tag,
    Ticket,
    User,
)
from app.models.enums import (
    MessageVisibility,
    TicketPriority,
    TicketSource,
    TicketStatus,
    UserRole,
)
from app.schemas.ticket import (
    PersonRef,
    ProjectOption,
    ProjectRef,
    RatingOut,
    StaffOption,
    TicketCreate,
    TicketDetail,
    TicketRef,
    TicketUpdate,
)
from app.services import activity, notify, permissions, ticket_rules, ticket_status
from app.services.access import get_visible_ticket, visible_projects, visible_tickets
from app.services.errors import ConflictError, NotFoundError, RuleError

S = TicketStatus


# --- Reading ---


def is_overdue(ticket: Ticket) -> bool:
    return (
        ticket.due_at is not None
        and ticket.status not in ticket_status.DONE
        and ticket.due_at < clock.utcnow()
    )


def _person(user: User) -> PersonRef:
    return PersonRef(id=user.id, full_name=user.full_name)


def _may_edit(user: User) -> bool:
    return user.role != UserRole.CUSTOMER and permissions.allows(
        user, "tickets", "update"
    )


def ticket_detail(user: User, ticket: Ticket) -> TicketDetail:
    project = ticket.project
    merged = ticket.merged_into
    allowed = (
        ticket_status.next_statuses(ticket.status, ticket.owner_id is not None)
        if _may_edit(user) and merged is None
        else []
    )
    return TicketDetail(
        id=ticket.id,
        number=ticket.display_number,
        title=ticket.title,
        description=ticket.description,
        type=ticket.type,
        priority=ticket.priority,
        status=ticket.status,
        source=ticket.source,
        project=ProjectRef(
            id=project.id,
            name=project.name,
            customer_id=project.customer_id,
            customer_name=project.customer.name,
        ),
        owner=None if ticket.owner is None else _person(ticket.owner),
        helpers=[
            _person(u) for u in sorted(ticket.assignees, key=lambda u: u.full_name)
        ],
        # Tags are the staff's own labels.
        tags=[]
        if user.role == UserRole.CUSTOMER
        else sorted(tag.name for tag in ticket.tags),
        created_by=_person(ticket.created_by),
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        due_at=ticket.due_at,
        resolved_at=ticket.resolved_at,
        closed_at=ticket.closed_at,
        is_overdue=is_overdue(ticket),
        reopen_count=ticket.reopen_count,
        merged_into=None
        if merged is None
        else TicketRef(
            id=merged.id,
            number=merged.display_number,
            title=merged.title,
            status=merged.status,
        ),
        allowed_statuses=allowed,
        rating=None
        if ticket.rating is None
        else RatingOut(
            score=ticket.rating.score,
            comment=ticket.rating.comment,
            created_at=ticket.rating.created_at,
        ),
    )


def raise_options(db: Session, user: User) -> list[ProjectOption]:
    """Active projects of active customers that this person may see."""
    query = (
        visible_projects(user)
        .join(Customer, Customer.id == Project.customer_id)
        .where(Project.is_active, Customer.is_active)
        .order_by(func.lower(Customer.name), func.lower(Project.name), Project.id)
    )
    return [
        ProjectOption(id=p.id, name=p.name, customer_name=p.customer.name)
        for p in db.scalars(query)
    ]


def search_tags(db: Session, text: str | None) -> list[str]:
    query = select(Tag.name).order_by(Tag.name).limit(20)
    if text:
        query = query.where(func.lower(Tag.name).contains(text.strip().lower()))
    return list(db.scalars(query))


# --- Who may work on a ticket ---


def can_work_on(db: Session, user: User, project_id: uuid.UUID) -> bool:
    """Active staff with the edit right, who can see the project."""
    if not user.is_active or user.role == UserRole.CUSTOMER:
        return False
    if not permissions.allows(user, "tickets", "update"):
        return False
    if permissions.sees_every_project(user):
        return True
    return db.get(ProjectMember, (project_id, user.id)) is not None


def _assignable(db: Session, ticket: Ticket, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None or user.role == UserRole.CUSTOMER:
        raise RuleError("Only staff can work on tickets.")
    if not user.is_active:
        raise RuleError(f"{user.full_name} is deactivated.")
    if not can_work_on(db, user, ticket.project_id):
        raise RuleError(
            f"{user.full_name} cannot work on this project. "
            "Add them to the project team first."
        )
    return user


def all_staff(db: Session) -> list[StaffOption]:
    """Active staff, for the owner filter of the ticket list."""
    staff = db.scalars(
        select(User)
        .where(User.is_active, User.role != UserRole.CUSTOMER)
        .order_by(func.lower(User.full_name), User.id)
    )
    return [
        StaffOption(
            id=u.id, full_name=u.full_name, role_label=permissions.role_label(u)
        )
        for u in staff
    ]


def assignable_staff(db: Session, ticket: Ticket) -> list[StaffOption]:
    staff = db.scalars(
        select(User)
        .where(User.is_active, User.role != UserRole.CUSTOMER)
        .order_by(func.lower(User.full_name), User.id)
    )
    return [
        StaffOption(
            id=u.id, full_name=u.full_name, role_label=permissions.role_label(u)
        )
        for u in staff
        if can_work_on(db, u, ticket.project_id)
    ]


# --- Create and edit ---


def _clean_tags(names: list[str]) -> list[str]:
    return sorted({" ".join(name.split()).lower() for name in names if name.strip()})


def _tag_rows(db: Session, names: list[str]) -> list[Tag]:
    """Tags by name, adding new ones. Safe when two people add one at once."""
    if not names:
        return []
    db.execute(
        insert(Tag).values([{"name": name} for name in names]).on_conflict_do_nothing()
    )
    return list(db.scalars(select(Tag).where(func.lower(Tag.name).in_(names))))


def create_ticket(
    db: Session,
    user: User,
    data: TicketCreate,
    *,
    source: TicketSource | None = None,
) -> Ticket:
    project = db.scalar(visible_projects(user).where(Project.id == data.project_id))
    if project is None:
        raise NotFoundError("Project not found.")
    if not project.is_active or not project.customer.is_active:
        raise RuleError("This project does not take new tickets.")
    is_customer = user.role == UserRole.CUSTOMER
    priority = (
        TicketPriority.MEDIUM if is_customer or data.priority is None else data.priority
    )
    now = clock.utcnow()
    ticket = Ticket(
        title=data.title,
        description=data.description,
        type=data.type,
        priority=priority,
        source=source or (TicketSource.PORTAL if is_customer else TicketSource.MANUAL),
        status=S.NEW,
        project=project,
        created_by=user,
        created_at=now,
        updated_at=now,
        due_at=ticket_rules.due_for(db, priority, now),
    )
    if not is_customer:
        ticket.tags = _tag_rows(db, _clean_tags(data.tags))
    db.add(ticket)
    db.flush()
    activity.record(
        db,
        ticket,
        user,
        "ticket.created",
        {"title": ticket.title, "priority": priority.value, "type": ticket.type.value},
    )
    notify.ticket_created(db, ticket, user)
    return ticket


def update_ticket(db: Session, user: User, ticket: Ticket, data: TicketUpdate) -> None:
    changes: dict[str, list[Any]] = {}
    for field in ("title", "description", "type", "priority"):
        new = getattr(data, field)
        old = getattr(ticket, field)
        if new is not None and new != old:
            changes[field] = [str(old)[:500], str(new)[:500]]
            setattr(ticket, field, new)
    if "priority" in changes:
        # Counted from creation; after a reopen, from now.
        start = ticket.created_at if ticket.reopen_count == 0 else clock.utcnow()
        due = ticket_rules.due_for(db, ticket.priority, start)
        if due != ticket.due_at:
            old_due, ticket.due_at = ticket.due_at, due
            changes["due_at"] = [
                None if old_due is None else old_due.isoformat(),
                None if due is None else due.isoformat(),
            ]
    if changes:
        activity.record(db, ticket, user, "ticket.updated", {"changes": changes})
    if data.tags is not None:
        wanted = _clean_tags(data.tags)
        current = sorted(tag.name for tag in ticket.tags)
        if wanted != current:
            ticket.tags = _tag_rows(db, wanted)
            activity.record(
                db,
                ticket,
                user,
                "ticket.tags_changed",
                {
                    "added": [n for n in wanted if n not in current],
                    "removed": [n for n in current if n not in wanted],
                },
            )
    db.flush()


def assign(
    db: Session,
    user: User,
    ticket: Ticket,
    owner_id: uuid.UUID | None,
    helper_ids: list[uuid.UUID],
) -> None:
    """Set the owner and the helpers. A new ticket with an owner is Assigned."""
    if owner_id is None and ticket.owner_id is not None:
        raise RuleError("A ticket's owner can be changed but not removed.")
    wanted = list(dict.fromkeys(helper_ids))
    if owner_id is not None and owner_id in wanted:
        raise RuleError("The owner cannot also be a helper.")
    details: dict[str, Any] = {}
    new_owner: User | None = None
    if owner_id is not None and owner_id != ticket.owner_id:
        owner = _assignable(db, ticket, owner_id)
        new_owner = owner
        old = ticket.owner
        details["owner"] = [None if old is None else old.full_name, owner.full_name]
        ticket.owner = owner
    current = {u.id: u for u in ticket.assignees}
    added = [_assignable(db, ticket, uid) for uid in wanted if uid not in current]
    removed = [u for uid, u in current.items() if uid not in wanted]
    for helper in removed:
        ticket.assignees.remove(helper)
    ticket.assignees.extend(added)
    if added:
        details["helpers_added"] = [u.full_name for u in added]
    if removed:
        details["helpers_removed"] = [u.full_name for u in removed]
    if details:
        activity.record(db, ticket, user, "ticket.assigned", details)
    if ticket.status == S.NEW and ticket.owner is not None:
        _set_status(db, user, ticket, S.ASSIGNED)
    notify.ticket_assigned(db, ticket, user, new_owner, added)
    db.flush()


# --- Status ---


def _set_status(db: Session, user: User | None, ticket: Ticket, status: S) -> None:
    old = ticket.status
    now = clock.utcnow()
    reopened = ticket_status.is_reopen(old, status)
    ticket.status = status
    if status == S.RESOLVED:
        ticket.resolved_at = now
    if status == S.CLOSED:
        ticket.closed_at = now
    details: dict[str, Any] = {"from": old.value, "to": status.value}
    if reopened:
        ticket.reopen_count += 1
        ticket.resolved_at = None
        ticket.closed_at = None
        ticket.due_at = ticket_rules.due_for(db, ticket.priority, now)
        details["reopened"] = True
    activity.record(db, ticket, user, "ticket.status_changed", details)
    if status == S.RESOLVED:
        notify.ticket_resolved(db, ticket, user)


def change_status(db: Session, user: User | None, ticket: Ticket, status: S) -> None:
    """Move a ticket, if the rules allow it.

    The row is read again and locked first: if two people change the same
    ticket at once, the second sees the first one's status and is refused.
    """
    db.refresh(ticket, with_for_update=True)
    if ticket.merged_into_id is not None:
        raise RuleError("This ticket was merged into another one.")
    ticket_status.check_move(ticket.status, status, ticket.owner_id is not None)
    _set_status(db, user, ticket, status)
    db.flush()


# --- Merge ---


def merge_candidates(
    db: Session, user: User, ticket: Ticket, text: str | None
) -> list[TicketRef]:
    """Open tickets in the same project that this one could be merged into."""
    query = (
        visible_tickets(user)
        .where(
            Ticket.project_id == ticket.project_id,
            Ticket.id != ticket.id,
            Ticket.merged_into_id.is_(None),
            Ticket.status != S.CLOSED,
        )
        .order_by(Ticket.number.desc())
        .limit(50)
    )
    if text and text.strip():
        words = text.strip()
        digits = words.upper().removeprefix("TKT-")
        conditions: list[ColumnElement[bool]] = [Ticket.title.ilike(f"%{words}%")]
        if digits.isdigit():
            conditions.append(Ticket.number == int(digits))
        query = query.where(or_(*conditions))
    return [
        TicketRef(id=t.id, number=t.display_number, title=t.title, status=t.status)
        for t in db.scalars(query)
    ]


def merge(db: Session, user: User, source: Ticket, target_id: uuid.UUID) -> Ticket:
    """Move every message and file of `source` to the target, then close it."""
    target = get_visible_ticket(db, user, target_id)
    if target is None:
        raise NotFoundError("Ticket not found.")
    if target.id == source.id:
        raise RuleError("A ticket cannot be merged into itself.")
    db.refresh(source, with_for_update=True)
    if source.merged_into_id is not None:
        raise RuleError("This ticket was already merged.")
    if target.project_id != source.project_id:
        raise RuleError("Only tickets in the same project can be merged.")
    if target.merged_into_id is not None or target.status == S.CLOSED:
        raise RuleError(f"{target.display_number} is closed. Choose an open ticket.")

    db.execute(
        update(Message)
        .where(Message.ticket_id == source.id)
        .values(ticket_id=target.id)
    )
    db.execute(
        update(Attachment)
        .where(Attachment.ticket_id == source.id)
        .values(ticket_id=target.id)
    )
    db.add(
        Message(
            ticket_id=target.id,
            author_id=source.created_by_id,
            visibility=MessageVisibility.PUBLIC,
            body=(
                f"Merged from {source.display_number}: {source.title}\n\n"
                f"{source.description}"
            ),
        )
    )
    old_status = source.status
    source.merged_into_id = target.id
    if old_status != S.CLOSED:
        source.status = S.CLOSED
        source.closed_at = clock.utcnow()
    activity.record(
        db,
        source,
        user,
        "ticket.merged_into",
        {
            "target": {"id": str(target.id), "number": target.display_number},
            "from_status": old_status.value,
        },
    )
    activity.record(
        db,
        target,
        user,
        "ticket.merged_from",
        {"source": {"id": str(source.id), "number": source.display_number}},
    )
    db.flush()
    db.expire(source)
    return target


# --- Customer portal ---


def confirm_fixed(db: Session, user: User, ticket: Ticket) -> None:
    """The customer says the fix works: Resolved becomes Closed."""
    db.refresh(ticket, with_for_update=True)
    if ticket.status != S.RESOLVED:
        raise RuleError("Only a ticket marked as fixed can be confirmed.")
    _set_status(db, user, ticket, S.CLOSED)
    db.flush()


def reopen(db: Session, user: User, ticket: Ticket, reason: str | None) -> None:
    """Still broken: a resolved or closed ticket goes back to In progress."""
    db.refresh(ticket, with_for_update=True)
    if ticket.merged_into_id is not None:
        raise RuleError("This ticket was merged. Reply on the ticket it went into.")
    if ticket.status not in ticket_status.DONE:
        raise RuleError("Only a fixed or closed ticket can be reopened.")
    _set_status(db, user, ticket, S.IN_PROGRESS)
    if reason:
        db.add(
            Message(
                ticket_id=ticket.id,
                author_id=user.id,
                visibility=MessageVisibility.PUBLIC,
                body=reason,
            )
        )
    notify.ticket_reopened(db, ticket, user, reason)
    db.flush()


def rate(
    db: Session, user: User, ticket: Ticket, score: int, comment: str | None
) -> None:
    """One rating per ticket, after it is closed."""
    if ticket.status != S.CLOSED or ticket.merged_into_id is not None:
        raise RuleError("You can rate a ticket once it is closed.")
    if db.scalar(select(Rating.id).where(Rating.ticket_id == ticket.id)):
        raise ConflictError("This ticket was already rated.")
    db.add(
        Rating(
            ticket_id=ticket.id,
            rated_by_id=user.id,
            score=score,
            comment=comment or None,
        )
    )
    activity.record(db, ticket, user, "ticket.rated", {"score": score})
    db.flush()
    db.expire(ticket, ["rating"])
