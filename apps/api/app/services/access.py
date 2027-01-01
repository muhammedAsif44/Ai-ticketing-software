"""Who may see what. Every query for a user's tickets must start here.

- Admin, and staff roles with ticket scope ALL: every ticket.
- Other staff: tickets of their teams, tickets they own or help on, and
  tickets raised for them.
- Requester: only their own tickets.
"""

import uuid

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session

from app.models import TeamMember, Ticket, User
from app.models.enums import UserRole
from app.services.permissions import allows, sees_every_ticket


def team_ids_of(user: User) -> Select[tuple[uuid.UUID]]:
    return select(TeamMember.team_id).where(TeamMember.user_id == user.id)


def visible_tickets(user: User) -> Select[tuple[Ticket]]:
    """A query of only the tickets this user is allowed to see."""
    query = select(Ticket)
    if sees_every_ticket(user):
        return query
    own = Ticket.created_by_id == user.id
    if user.role == UserRole.CUSTOMER:
        return query.where(own)
    return query.where(
        or_(
            own,
            Ticket.team_id.in_(team_ids_of(user)),
            Ticket.owner_id == user.id,
            Ticket.assignees.any(User.id == user.id),
        )
    )


def get_visible_ticket(db: Session, user: User, ticket_id: uuid.UUID) -> Ticket | None:
    return db.scalar(visible_tickets(user).where(Ticket.id == ticket_id))


def can_open(db: Session, user: User, ticket: Ticket) -> bool:
    """Whether this person may open this ticket right now."""
    if not user.is_active or not allows(user, "tickets", "read"):
        return False
    db.flush()  # the query below must see changes made in this request
    return get_visible_ticket(db, user, ticket.id) is not None
