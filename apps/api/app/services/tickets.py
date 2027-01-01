"""Tickets: create, edit, assign, status, merge. No HTTP code here.

Every change writes a history row in the same transaction
(app/services/activity.py). Status rules live in app/services/ticket_status.py.
"""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.orm import Session

from app.core import clock
from app.models import (
    Attachment,
    CatalogueEntry,
    Department,
    Location,
    Message,
    Rating,
    Team,
    TeamMember,
    Ticket,
    User,
)
from app.models.enums import (
    Level,
    MessageVisibility,
    TicketPriority,
    TicketSource,
    TicketStatus,
    UserRole,
)
from app.schemas.catalogue import CatalogueRef
from app.schemas.ticket import (
    NamedRef,
    PersonRef,
    RatingOut,
    StaffOption,
    TicketCreate,
    TicketDetail,
    TicketRef,
    TicketUpdate,
    Triage,
)
from app.services import (
    activity,
    catalogue,
    directory,
    notify,
    permissions,
    tags,
    ticket_number,
    ticket_priority,
    ticket_rules,
    ticket_status,
)
from app.services.access import get_visible_ticket, visible_tickets
from app.services.errors import ConflictError, NotFoundError, RuleError
from app.services.paging import matches

S = TicketStatus
# For the history: field name -> [old value, new value].
Changes = dict[str, list[Any]]


# --- Reading ---


def is_overdue(ticket: Ticket) -> bool:
    return (
        ticket.due_at is not None
        and ticket.status not in ticket_status.DONE
        and ticket.due_at < clock.utcnow()
    )


def _person(user: User) -> PersonRef:
    return PersonRef(id=user.id, full_name=user.full_name)


def _ref(record: Team | Department | Location | None) -> NamedRef | None:
    return None if record is None else NamedRef(id=record.id, name=record.name)


def _may_edit(user: User) -> bool:
    return user.role != UserRole.CUSTOMER and permissions.allows(
        user, "tickets", "update"
    )


def _triage(db: Session, ticket: Ticket) -> Triage:
    impact, urgency = ticket.impact, ticket.urgency
    return Triage(
        impact=impact,
        urgency=urgency,
        matrix_priority=None
        if impact is None or urgency is None
        else ticket_priority.calculate(db, impact, urgency),
        overridden=ticket.priority_overridden,
        reason=ticket.priority_override_reason,
    )


def _entry(record: CatalogueEntry | None) -> CatalogueRef | None:
    return None if record is None else CatalogueRef.model_validate(record)


def ticket_detail(db: Session, user: User, ticket: Ticket) -> TicketDetail:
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
        request_type=ticket.request_type,
        category=_entry(ticket.category),
        subcategory=_entry(ticket.subcategory),
        service=_entry(ticket.service),
        issue_type=_entry(ticket.issue_type),
        priority=ticket.priority,
        triage=None if user.role == UserRole.CUSTOMER else _triage(db, ticket),
        status=ticket.status,
        source=ticket.source,
        team=_ref(ticket.team),
        department=_ref(ticket.department),
        location=_ref(ticket.location),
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


# --- Who may work on a ticket ---


def can_work_on(db: Session, user: User, team_id: uuid.UUID | None) -> bool:
    """Active staff with the edit right, on the team (if the ticket has one).
    People who see every ticket may work on any of them."""
    if not user.is_active or user.role == UserRole.CUSTOMER:
        return False
    if not permissions.allows(user, "tickets", "update"):
        return False
    if team_id is None or permissions.sees_every_ticket(user):
        return True
    return db.get(TeamMember, (team_id, user.id)) is not None


def _assignable(db: Session, team_id: uuid.UUID | None, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None or user.role == UserRole.CUSTOMER:
        raise RuleError("Only staff can work on tickets.")
    if not user.is_active:
        raise RuleError(f"{user.full_name} is deactivated.")
    if not can_work_on(db, user, team_id):
        raise RuleError(
            f"{user.full_name} is not on this team. Add them to the team first."
        )
    return user


def _active_people(db: Session, *, staff_only: bool) -> list[User]:
    query = select(User).where(User.is_active)
    if staff_only:
        query = query.where(User.role != UserRole.CUSTOMER)
    return list(db.scalars(query.order_by(func.lower(User.full_name), User.id)))


def staff_option(user: User) -> StaffOption:
    return StaffOption(
        id=user.id,
        full_name=user.full_name,
        role_label=permissions.role_label(user),
    )


def all_staff(db: Session) -> list[StaffOption]:
    """Active staff, for the owner filter of the ticket list."""
    return [staff_option(u) for u in _active_people(db, staff_only=True)]


def requester_options(db: Session) -> list[StaffOption]:
    """Active people staff may raise a ticket for."""
    return [staff_option(u) for u in _active_people(db, staff_only=False)]


def assignable_staff(db: Session, team_id: uuid.UUID | None) -> list[StaffOption]:
    return [
        staff_option(u)
        for u in _active_people(db, staff_only=True)
        if can_work_on(db, u, team_id)
    ]


# --- Create and edit ---


def _can_still_work(user: User) -> bool:
    return user.is_active and user.role != UserRole.CUSTOMER


def _release(db: Session, actor: User | None, ticket: Ticket, person: User) -> None:
    """Take this person off the ticket, as owner and as helper."""
    details: dict[str, Any] = {}
    if ticket.owner_id == person.id:
        details["owner"] = [person.full_name, None]
        ticket.owner = None
    if person in ticket.assignees:
        details["helpers_removed"] = [person.full_name]
        ticket.assignees.remove(person)
    if details:
        activity.record(db, ticket, actor, "ticket.assigned", details)


def release_open_tickets(db: Session, actor: User, person: User) -> None:
    """Someone who can no longer work: their open tickets go back to Unassigned."""
    theirs = or_(
        Ticket.owner_id == person.id, Ticket.assignees.any(User.id == person.id)
    )
    open_tickets = select(Ticket).where(
        theirs, Ticket.status.not_in(ticket_status.DONE)
    )
    for ticket in db.scalars(open_tickets):
        _release(db, actor, ticket, person)
    db.flush()


def _ensure_not_merged(ticket: Ticket) -> None:
    if ticket.merged_into_id is not None:
        raise RuleError("This ticket was merged into another one.")


def create_ticket(
    db: Session,
    user: User,
    data: TicketCreate,
    *,
    source: TicketSource | None = None,
) -> Ticket:
    is_customer = user.role == UserRole.CUSTOMER
    requester = user
    if data.requester_id not in (None, user.id):
        if is_customer:
            raise RuleError("You can only raise tickets for yourself.")
        found = db.get(User, data.requester_id)
        if found is None or not found.is_active:
            raise RuleError("Choose an active person as the requester.")
        requester = found
    department_id = data.department_id or requester.department_id
    location_id = data.location_id or requester.location_id
    # Only a picked entry is checked; the requester's own is taken as it is.
    if data.department_id is not None:
        directory.active_entry(db, Department, data.department_id)
    if data.location_id is not None:
        directory.active_entry(db, Location, data.location_id)
    # An email has no category: the ticket starts as "Not categorised".
    if (
        is_customer
        and source is None
        and data.category_id is None
        and catalogue.has_active_category(db)
    ):
        raise RuleError("Choose a category.")
    about = catalogue.choose(
        db, data, catalogue.Classification(request_type=data.request_type)
    )
    # Requesters do not choose these two; anything they send is ignored.
    impact = urgency = ticket_priority.DEFAULT_LEVEL
    if not is_customer:
        impact, urgency = data.impact or impact, data.urgency or urgency
    priority = ticket_priority.calculate(db, impact, urgency)
    now = clock.utcnow()
    ticket = Ticket(
        title=data.title,
        description=data.description,
        number_year=ticket_number.year_of(db, now),
        request_type=about.request_type,
        category=about.category,
        subcategory=about.subcategory,
        service=about.service,
        issue_type=about.issue_type,
        impact=impact,
        urgency=urgency,
        priority=priority,
        source=source or (TicketSource.PORTAL if is_customer else TicketSource.MANUAL),
        status=S.NEW,
        department_id=department_id,
        location_id=location_id,
        created_by=requester,
        created_at=now,
        updated_at=now,
        due_at=ticket_rules.due_for(db, priority, now),
    )
    if not is_customer:
        ticket.tags = tags.rows_for(db, tags.clean_all(data.tags))
    db.add(ticket)
    db.flush()
    activity.record(
        db,
        ticket,
        user,
        "ticket.created",
        {
            "title": ticket.title,
            "priority": priority.value,
            "request_type": about.request_type.value,
        },
    )
    notify.ticket_created(db, ticket, user)
    return ticket


def _update_placement(
    db: Session,
    ticket: Ticket,
    data: TicketUpdate,
    changes: Changes,
) -> None:
    """Department and location, when sent. History keeps their names."""
    for field, model in (("department", Department), ("location", Location)):
        key = f"{field}_id"
        if key not in data.model_fields_set:
            continue
        new_id: uuid.UUID | None = getattr(data, key)
        old = getattr(ticket, field)
        if new_id == getattr(ticket, key):
            continue
        new = None if new_id is None else directory.active_entry(db, model, new_id)
        setattr(ticket, field, new)
        changes[field] = [
            None if old is None else old.name,
            None if new is None else new.name,
        ]


def _update_classification(
    db: Session, ticket: Ticket, data: TicketUpdate, changes: Changes
) -> None:
    """Request type, category, subcategory, service and issue type."""
    old = catalogue.classification_of(ticket)
    new = catalogue.choose(db, data, old)
    if new.request_type != old.request_type:
        ticket.request_type = new.request_type
        changes["request_type"] = [old.request_type.value, new.request_type.value]
    for field in catalogue.RECORD_FIELDS:
        before, after = getattr(old, field), getattr(new, field)
        if after is not before:
            setattr(ticket, field, after)
            changes[field] = [
                None if before is None else before.name,
                None if after is None else after.name,
            ]


def _set_priority(
    db: Session, ticket: Ticket, priority: TicketPriority, changes: Changes
) -> None:
    """A new priority also moves the due date."""
    if priority == ticket.priority:
        return
    changes["priority"] = [ticket.priority.value, priority.value]
    ticket.priority = priority
    # Counted from creation; after a reopen, from now.
    start = ticket.created_at if ticket.reopen_count == 0 else clock.utcnow()
    due = ticket_rules.due_for(db, priority, start)
    if due != ticket.due_at:
        old_due, ticket.due_at = ticket.due_at, due
        changes["due_at"] = [
            None if old_due is None else old_due.isoformat(),
            None if due is None else due.isoformat(),
        ]


def _update_triage(
    db: Session, ticket: Ticket, data: TicketUpdate, changes: Changes
) -> None:
    """Impact and urgency. The priority follows, unless it was set by hand."""
    impact = data.impact or ticket.impact
    urgency = data.urgency or ticket.urgency
    if (impact, urgency) == (ticket.impact, ticket.urgency):
        return
    if impact is None or urgency is None:
        raise RuleError("Choose both the impact and the urgency.")
    levels: tuple[tuple[str, Level], ...] = (("impact", impact), ("urgency", urgency))
    for field, new in levels:
        old: Level | None = getattr(ticket, field)
        if new != old:
            changes[field] = [None if old is None else old.value, new.value]
    ticket.impact, ticket.urgency = impact, urgency
    if not ticket.priority_overridden:
        _set_priority(
            db, ticket, ticket_priority.calculate(db, impact, urgency), changes
        )


def update_ticket(db: Session, user: User, ticket: Ticket, data: TicketUpdate) -> None:
    # Locked, so an override made at the same moment is seen and kept.
    db.refresh(ticket, with_for_update=True)
    _ensure_not_merged(ticket)
    changes: Changes = {}
    for field in ("title", "description"):
        new = getattr(data, field)
        old = getattr(ticket, field)
        if new is not None and new != old:
            changes[field] = [str(old)[:500], str(new)[:500]]
            setattr(ticket, field, new)
    _update_classification(db, ticket, data, changes)
    _update_triage(db, ticket, data, changes)
    _update_placement(db, ticket, data, changes)
    if changes:
        activity.record(db, ticket, user, "ticket.updated", {"changes": changes})
    if data.tags is not None:
        wanted = tags.clean_all(data.tags)
        current = sorted(tag.name for tag in ticket.tags)
        if wanted != current:
            ticket.tags = tags.rows_for(db, wanted)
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


def override_priority(
    db: Session, user: User, ticket: Ticket, priority: TicketPriority, reason: str
) -> None:
    """Set the priority by hand. Impact and urgency no longer change it."""
    db.refresh(ticket, with_for_update=True)
    _ensure_not_merged(ticket)
    changes: Changes = {}
    _set_priority(db, ticket, priority, changes)
    ticket.priority_overridden, ticket.priority_override_reason = True, reason
    activity.record(
        db,
        ticket,
        user,
        "ticket.priority_overridden",
        {"priority": priority.value, "reason": reason, "changes": changes},
    )
    db.flush()


def clear_override(db: Session, user: User, ticket: Ticket) -> None:
    """Back to the priority that the matrix gives."""
    db.refresh(ticket, with_for_update=True)
    _ensure_not_merged(ticket)
    if not ticket.priority_overridden:
        raise RuleError("The priority of this ticket was not set by hand.")
    if ticket.impact is None or ticket.urgency is None:
        raise RuleError("Choose the impact and the urgency first.")
    priority = ticket_priority.calculate(db, ticket.impact, ticket.urgency)
    changes: Changes = {}
    _set_priority(db, ticket, priority, changes)
    ticket.priority_overridden, ticket.priority_override_reason = False, None
    activity.record(
        db,
        ticket,
        user,
        "ticket.priority_from_matrix",
        {"priority": priority.value, "changes": changes},
    )
    db.flush()


def assign(
    db: Session,
    user: User,
    ticket: Ticket,
    owner_id: uuid.UUID | None,
    helper_ids: list[uuid.UUID],
    team_id: uuid.UUID | None = None,
) -> None:
    """Set the team, owner and helpers. A new ticket with an owner is Assigned.

    team_id None keeps the current team. After a team change the owner may be
    left empty: the ticket then waits in that team's queue.
    """
    _ensure_not_merged(ticket)
    moved = team_id is not None and team_id != ticket.team_id
    if owner_id is None and ticket.owner_id is not None and not moved:
        raise RuleError("A ticket's owner can be changed but not removed.")
    wanted = list(dict.fromkeys(helper_ids))
    if owner_id is not None and owner_id in wanted:
        raise RuleError("The owner cannot also be a helper.")

    # Check everyone and everything first, then change the ticket.
    team = (
        directory.active_entry(db, Team, team_id)
        if moved and team_id is not None
        else ticket.team
    )
    target = None if team is None else team.id
    new_owner = (
        _assignable(db, target, owner_id)
        if owner_id is not None and (moved or owner_id != ticket.owner_id)
        else None
    )
    current = {u.id: u for u in ticket.assignees}
    # After a move, helpers who stay are checked against the new team too.
    checked = {
        uid: _assignable(db, target, uid)
        for uid in wanted
        if moved or uid not in current
    }

    details: dict[str, Any] = {}
    if moved and team is not None:
        old_team = ticket.team
        details["team"] = [None if old_team is None else old_team.name, team.name]
        ticket.team = team
    if owner_id != ticket.owner_id:
        old = ticket.owner
        details["owner"] = [
            None if old is None else old.full_name,
            None if new_owner is None else new_owner.full_name,
        ]
        ticket.owner = new_owner
    else:
        new_owner = None  # the same person: nothing to announce
    added = [checked[uid] for uid in wanted if uid not in current]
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
    if moved and ticket.owner is None:
        notify.ticket_moved(db, ticket, user)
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
    if reopened:  # whoever worked on it may have left since
        people = ([ticket.owner] if ticket.owner else []) + list(ticket.assignees)
        for person in people:
            if not _can_still_work(person):
                _release(db, user, ticket, person)
    if status == S.RESOLVED:
        notify.ticket_resolved(db, ticket, user)


def change_status(db: Session, user: User | None, ticket: Ticket, status: S) -> None:
    """Move a ticket, if the rules allow it.

    The row is read again and locked first: if two people change the same
    ticket at once, the second sees the first one's status and is refused.
    """
    db.refresh(ticket, with_for_update=True)
    _ensure_not_merged(ticket)
    ticket_status.check_move(ticket.status, status, ticket.owner_id is not None)
    _set_status(db, user, ticket, status)
    db.flush()


# --- Merge ---


def merge_candidates(
    db: Session, user: User, ticket: Ticket, text: str | None
) -> list[TicketRef]:
    """Open tickets of the same requester that this one could be merged into."""
    query = (
        visible_tickets(user)
        .where(
            Ticket.created_by_id == ticket.created_by_id,
            Ticket.id != ticket.id,
            Ticket.merged_into_id.is_(None),
            Ticket.status != S.CLOSED,
        )
        .order_by(Ticket.number.desc())
        .limit(50)
    )
    if text and text.strip():
        words = text.strip()
        conditions: list[ColumnElement[bool]] = [matches(Ticket.title, words)]
        by_number = ticket_number.matches_number(words)
        if by_number is not None:
            conditions.append(by_number)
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
    # Merging moves messages: another person must never get to read them.
    if target.created_by_id != source.created_by_id:
        raise RuleError("Only tickets of the same requester can be merged.")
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
    # Tickets merged into this one earlier now point at the final ticket.
    db.execute(
        update(Ticket)
        .where(Ticket.merged_into_id == source.id)
        .values(merged_into_id=target.id)
    )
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


# --- Requester portal ---


def confirm_fixed(db: Session, user: User, ticket: Ticket) -> None:
    """The requester says the fix works: Resolved becomes Closed."""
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
