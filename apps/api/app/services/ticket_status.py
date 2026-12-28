"""Status rules for every ticket. Every status change goes through here."""

from app.models.enums import TicketStatus as S
from app.services.errors import RuleError

MOVES: dict[S, tuple[S, ...]] = {
    S.NEW: (S.ASSIGNED, S.CLOSED),
    S.ASSIGNED: (S.IN_PROGRESS, S.CLOSED),
    S.IN_PROGRESS: (S.WAITING_CUSTOMER, S.RESOLVED),
    S.WAITING_CUSTOMER: (S.IN_PROGRESS, S.RESOLVED),
    S.RESOLVED: (S.CLOSED, S.IN_PROGRESS),
    S.CLOSED: (S.IN_PROGRESS,),
}
LABELS: dict[S, str] = {
    S.NEW: "New",
    S.ASSIGNED: "Assigned",
    S.IN_PROGRESS: "In progress",
    S.WAITING_CUSTOMER: "Waiting on customer",
    S.RESOLVED: "Resolved",
    S.CLOSED: "Closed",
}
# Finished tickets: not open, never overdue.
DONE = frozenset({S.RESOLVED, S.CLOSED})


def is_reopen(current: S, target: S) -> bool:
    return current in DONE and target == S.IN_PROGRESS


def needs_owner(current: S, target: S) -> bool:
    """Assigned and In progress need an owner; a reopened ticket may have none."""
    if target == S.ASSIGNED:
        return True
    return target == S.IN_PROGRESS and not is_reopen(current, target)


def check_move(current: S, target: S, has_owner: bool) -> None:
    if target not in MOVES[current]:
        raise RuleError(
            f"A ticket cannot move from {LABELS[current]} to {LABELS[target]}."
        )
    if needs_owner(current, target) and not has_owner:
        raise RuleError("Choose an owner first.")


def next_statuses(current: S, has_owner: bool) -> list[S]:
    return [t for t in MOVES[current] if has_owner or not needs_owner(current, t)]
