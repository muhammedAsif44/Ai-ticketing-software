"""Who hears about what: in-app notifications and emails for ticket events.

Rules for every event:
- The person who made the change is not told about it.
- Requesters never hear about internal notes (email_out.queue refuses too).
- Emails are only written here; they are sent after the commit.
"""

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import Message, Notification
from app.models.enums import MessageVisibility, UserRole
from app.models.ticket import Ticket
from app.models.user import User
from app.services import email_out, permissions
from app.services.access import can_open

PUBLIC = MessageVisibility.PUBLIC
INTERNAL = MessageVisibility.INTERNAL
SNIPPET = 300
# Kinds that quote an internal note. Only people who read notes may see them.
NOTE_KINDS = ("message.note", "message.note_mention")


def _is_staff(user: User) -> bool:
    return user.role != UserRole.CUSTOMER


def _people(users: Iterable[User], actor: User | None) -> list[User]:
    """Active people, each once, without the actor."""
    seen: set[uuid.UUID] = set() if actor is None else {actor.id}
    result: list[User] = []
    for user in users:
        if user.id not in seen and user.is_active:
            seen.add(user.id)
            result.append(user)
    return result


def _team(db: Session, ticket: Ticket) -> list[User]:
    """The ticket's team. Without one (or with an empty one), the people who
    see every ticket, so someone can give it a team."""
    if ticket.team is not None:
        members = [u for u in ticket.team.members if _is_staff(u)]
        if members:
            return members
    staff = db.scalars(select(User).where(User.role != UserRole.CUSTOMER))
    return [
        u
        for u in staff
        if permissions.sees_every_ticket(u)
        and permissions.allows(u, "tickets", "update")
    ]


def _workers(db: Session, ticket: Ticket) -> list[User]:
    """Owner and helpers; the team when none of them can open the ticket."""
    people = ([ticket.owner] if ticket.owner else []) + list(ticket.assignees)
    return [u for u in people if can_open(db, u, ticket)] or _team(db, ticket)


def _requester(ticket: Ticket) -> list[User]:
    creator = ticket.created_by
    return [creator] if creator.role == UserRole.CUSTOMER else []


def _tell(
    db: Session,
    user: User,
    ticket: Ticket,
    kind: str,
    title: str,
    text: str,
    *,
    email: tuple[str, str] | None = None,
    visibility: MessageVisibility = PUBLIC,
) -> None:
    """One in-app notification, plus an email when `email` (subject, body) is given.

    Nothing for someone who cannot open the ticket.
    """
    if not can_open(db, user, ticket):
        return
    if visibility == INTERNAL and not permissions.reads_notes(user):
        return
    db.add(
        Notification(
            user_id=user.id,
            ticket_id=ticket.id,
            kind=kind,
            title=title[:200],
            body=text[:SNIPPET],
        )
    )
    if email is not None:
        subject, body = email
        email_out.queue(
            db,
            to=user,
            ticket=ticket,
            subject=subject,
            body=body,
            visibility=visibility,
        )


def ticket_created(db: Session, ticket: Ticket, actor: User) -> None:
    number = ticket.display_number
    body = (
        f"{ticket.created_by.full_name} has a new ticket.\n\n"
        f"{ticket.title}\n\n{ticket.description}"
    )
    for user in _people(_team(db, ticket), actor):
        _tell(
            db,
            user,
            ticket,
            "ticket.created",
            f"{number}: new ticket",
            ticket.title,
            email=(f"New ticket: {ticket.title}", body),
        )
    for requester in _requester(ticket):
        # A receipt they can reply to. No in-app line for their own ticket.
        email_out.queue(
            db,
            to=requester,
            ticket=ticket,
            subject=f"We received your ticket: {ticket.title}",
            body=(
                f"Thank you. We received your ticket {number} and will answer "
                f"here.\n\n{ticket.title}\n\n{ticket.description}"
            ),
        )


def ticket_assigned(
    db: Session, ticket: Ticket, actor: User, owner: User | None, helpers: list[User]
) -> None:
    number = ticket.display_number
    for user in _people([owner] if owner else [], actor):
        _tell(
            db,
            user,
            ticket,
            "ticket.assigned",
            f"{number}: assigned to you",
            ticket.title,
            email=(
                f"Assigned to you: {ticket.title}",
                f"{actor.full_name} made you the owner of {number}.\n\n{ticket.title}",
            ),
        )
    for user in _people(helpers, actor):
        _tell(
            db,
            user,
            ticket,
            "ticket.assigned",
            f"{number}: you are helping",
            ticket.title,
            email=(
                f"You are helping on: {ticket.title}",
                f"{actor.full_name} added you as a helper on {number}.\n\n"
                f"{ticket.title}",
            ),
        )


def ticket_moved(db: Session, ticket: Ticket, actor: User) -> None:
    """Moved to a team with no owner yet: tell that team."""
    number = ticket.display_number
    for user in _people(_team(db, ticket), actor):
        _tell(
            db,
            user,
            ticket,
            "ticket.moved",
            f"{number}: moved to your team",
            ticket.title,
            email=(
                f"Moved to your team: {ticket.title}",
                f"{actor.full_name} moved {number} to your team.\n\n{ticket.title}",
            ),
        )


def message_added(
    db: Session, ticket: Ticket, message: Message, actor: User, mentioned: list[User]
) -> None:
    number = ticket.display_number
    internal = message.visibility == INTERNAL
    told: set[uuid.UUID] = {actor.id}
    where = "an internal note (staff only)" if internal else "a reply"
    for user in _people(mentioned, actor):
        if not _is_staff(user):
            continue
        told.add(user.id)
        _tell(
            db,
            user,
            ticket,
            "message.note_mention" if internal else "message.mention",
            f"{number}: {actor.full_name} mentioned you",
            message.body,
            email=(
                f"{actor.full_name} mentioned you: {ticket.title}",
                f"{actor.full_name} mentioned you in {where} on {number}:\n\n"
                f"{message.body}",
            ),
            visibility=message.visibility,
        )
    if internal:
        # Notes: an in-app line for the people working on it, and no email.
        for user in _people(_workers(db, ticket), actor):
            if user.id in told or not _is_staff(user):
                continue
            told.add(user.id)
            _tell(
                db,
                user,
                ticket,
                "message.note",
                f"{number}: new internal note",
                message.body,
                visibility=INTERNAL,
            )
        return
    if _is_staff(actor):
        recipients, title = _requester(ticket), f"{number}: new reply from support"
    else:
        recipients, title = _workers(db, ticket), f"{number}: {actor.full_name} replied"
    for user in _people(recipients, actor):
        if user.id in told:
            continue
        told.add(user.id)
        _tell(
            db,
            user,
            ticket,
            "message.reply",
            title,
            message.body,
            email=(
                f"New reply: {ticket.title}",
                f"{actor.full_name} wrote on {number}:\n\n{message.body}",
            ),
        )


def ticket_resolved(db: Session, ticket: Ticket, actor: User | None) -> None:
    number = ticket.display_number
    for user in _people(_requester(ticket), actor):
        _tell(
            db,
            user,
            ticket,
            "ticket.resolved",
            f"{number}: fixed, please confirm",
            ticket.title,
            email=(
                f"Fixed: {ticket.title}",
                f"The support team marked {number} as fixed.\n\n{ticket.title}\n\n"
                "Is it working for you now? Open the ticket to confirm the fix "
                "or to reopen it. You can also reply to this email.",
            ),
        )


def ticket_reopened(
    db: Session, ticket: Ticket, actor: User, reason: str | None
) -> None:
    number = ticket.display_number
    body = f"{actor.full_name} reopened {number}: {ticket.title}"
    if reason:
        body += f"\n\nWhat is still wrong:\n{reason}"
    for user in _people(_workers(db, ticket), actor):
        if not _is_staff(user):
            continue
        _tell(
            db,
            user,
            ticket,
            "ticket.reopened",
            f"{number}: reopened by {actor.full_name}",
            reason or ticket.title,
            email=(f"Reopened: {ticket.title}", body),
        )
