"""Fixed lists of allowed values. Stored as text with a CHECK constraint."""

from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "ADMIN"
    AGENT = "AGENT"
    CUSTOMER = "CUSTOMER"


class TicketStatus(StrEnum):
    NEW = "NEW"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING_CUSTOMER = "WAITING_CUSTOMER"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class TicketPriority(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class TicketType(StrEnum):
    BUG = "BUG"
    FEATURE_REQUEST = "FEATURE_REQUEST"
    SUPPORT_QUESTION = "SUPPORT_QUESTION"


class TicketSource(StrEnum):
    PORTAL = "PORTAL"
    EMAIL = "EMAIL"
    MANUAL = "MANUAL"


class MessageVisibility(StrEnum):
    PUBLIC = "PUBLIC"  # customer can see it
    INTERNAL = "INTERNAL"  # staff only, never shown to customers


class AuthTokenPurpose(StrEnum):
    INVITE = "INVITE"
    PASSWORD_RESET = "PASSWORD_RESET"


class TicketScope(StrEnum):
    """Which tickets a staff role sees."""

    TEAM = "TEAM"  # only projects the person is a team member of
    ALL = "ALL"  # every project


class EmailStatus(StrEnum):
    PENDING = "PENDING"  # waiting for the worker
    SENT = "SENT"
    FAILED = "FAILED"  # gave up after every retry


class InboundStatus(StrEnum):
    REPLY_ADDED = "REPLY_ADDED"  # added to an existing ticket
    TICKET_CREATED = "TICKET_CREATED"
    NEEDS_REVIEW = "NEEDS_REVIEW"  # no longer set; old rows may have it
    IGNORED = "IGNORED"  # auto-reply, loop, unknown sender...
    REJECTED = "REJECTED"  # looked like a reply, but failed a check
    DISMISSED = "DISMISSED"  # no longer set; old rows may have it
