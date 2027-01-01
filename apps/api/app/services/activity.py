"""Ticket history. Every change adds a row in the same transaction as the
change itself, so history and data can never disagree."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ActivityLog, Ticket, User
from app.models.enums import Level, RequestType, TicketPriority, TicketStatus
from app.schemas.ticket import HistoryEntry, PersonRef
from app.services.ticket_status import LABELS

_PRIORITY = {p.value: p.value.title() for p in TicketPriority}
_LEVEL = {level.value: level.value.title() for level in Level}
_REQUEST_TYPE = {
    RequestType.INCIDENT.value: "Incident",
    RequestType.SERVICE_REQUEST.value: "Service request",
    RequestType.QUESTION.value: "Question",
}
# Before request types, tickets had a type. Old history rows still say so.
_TYPE = {
    "BUG": "Bug",
    "FEATURE_REQUEST": "Feature request",
    "SUPPORT_QUESTION": "Support question",
}
_STATUS = {s.value: label for s, label in LABELS.items()}


def record(
    db: Session,
    ticket: Ticket,
    actor: User | None,
    action: str,
    details: dict[str, Any],
) -> None:
    db.add(
        ActivityLog(
            ticket_id=ticket.id,
            actor_id=None if actor is None else actor.id,
            action=action,
            details=details,
        )
    )


def _names(names: list[str]) -> str:
    return ", ".join(names)


def _updated(changes: dict[str, Any]) -> str:
    parts: list[str] = []
    for field, (old, new) in changes.items():
        match field:
            case "priority":
                parts.append(f"Priority: {_PRIORITY[old]} → {_PRIORITY[new]}")
            case "type":
                parts.append(f"Type: {_TYPE[old]} → {_TYPE[new]}")
            case "request_type":
                parts.append(
                    f"Request type: {_REQUEST_TYPE[old]} → {_REQUEST_TYPE[new]}"
                )
            case "impact" | "urgency":
                before = _LEVEL[old] if old else "none"
                parts.append(f"{field.title()}: {before} → {_LEVEL[new]}")
            case "title":
                parts.append(f'Title: "{new}"')
            case (
                "department"
                | "location"
                | "category"
                | "subcategory"
                | "service"
                | "issue_type"
            ):
                label = field.replace("_", " ").capitalize()
                parts.append(f"{label}: {old or 'none'} → {new or 'none'}")
            case "description":
                parts.append("Changed the description")
            case _:
                pass  # due_at follows the priority; no line of its own
    return "; ".join(parts) or "Edited the ticket"


def summary(action: str, details: dict[str, Any]) -> str:
    """One line in plain words for the history list."""
    match action:
        case "ticket.created":
            return "Created the ticket"
        case "ticket.status_changed":
            move = f"{_STATUS[details['from']]} → {_STATUS[details['to']]}"
            return f"Reopened: {move}" if details.get("reopened") else f"Status: {move}"
        case "ticket.updated":
            return _updated(details.get("changes", {}))
        case "ticket.priority_overridden":
            priority = _PRIORITY[details["priority"]]
            return f"Priority set by hand to {priority}: {details['reason']}"
        case "ticket.priority_from_matrix":
            priority = _PRIORITY[details["priority"]]
            return f"Priority follows the matrix again: {priority}"
        case "ticket.assigned":
            parts: list[str] = []
            if "team" in details:
                old, new = details["team"]
                parts.append(f"Team: {old or 'none'} → {new}")
            if "owner" in details:
                old, new = details["owner"]
                parts.append(f"Owner: {old or 'nobody'} → {new or 'nobody'}")
            if details.get("helpers_added"):
                parts.append(f"Added helper {_names(details['helpers_added'])}")
            if details.get("helpers_removed"):
                parts.append(f"Removed helper {_names(details['helpers_removed'])}")
            return "; ".join(parts) or "Changed helpers"
        case "ticket.tags_changed":
            parts = []
            if details.get("added"):
                parts.append(f"added {_names(details['added'])}")
            if details.get("removed"):
                parts.append(f"removed {_names(details['removed'])}")
            return f"Tags: {'; '.join(parts)}"
        case "ticket.merged_into":
            return f"Merged into {details['target']['number']}"
        case "ticket.rated":
            return f"Rated {details['score']} out of 5"
        case "ticket.merged_from":
            return f"{details['source']['number']} was merged into this ticket"
        case _:
            return action


def _person(user: User | None) -> PersonRef | None:
    # The join is an outer join: no user when the system made the change.
    return None if user is None else PersonRef(id=user.id, full_name=user.full_name)


def history(db: Session, ticket: Ticket) -> list[HistoryEntry]:
    rows = db.execute(
        select(ActivityLog, User)
        .outerjoin(User, User.id == ActivityLog.actor_id)
        .where(ActivityLog.ticket_id == ticket.id)
        .order_by(ActivityLog.created_at, ActivityLog.id)
    ).tuples()
    return [
        HistoryEntry(
            id=log.id,
            action=log.action,
            summary=summary(log.action, log.details),
            actor=_person(user),
            details=log.details,
            created_at=log.created_at,
        )
        for log, user in rows
    ]


def status_word(status: TicketStatus) -> str:
    return LABELS[status]
