"""Ticket emails: write them with the change, send them after the commit.

queue() adds an OutboundEmail row in the caller's transaction and remembers
its id on the session. Only when that transaction commits are the ids handed
to the worker (dispatch). A rollback forgets them, so nothing is sent for a
change that never happened. A sweep in the worker resends rows that are still
waiting, in case the hand-over itself failed (for example Redis was down).
"""

import base64
import hashlib
import hmac
import logging
import uuid
from collections.abc import Callable
from datetime import timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.models.email import OutboundEmail
from app.models.enums import EmailStatus, MessageVisibility, UserRole
from app.models.ticket import Ticket
from app.models.user import User

logger = logging.getLogger(__name__)

# Our emails start with this line. Text below it in a reply is the quoted
# email, so it is cut off when the reply is read back.
REPLY_MARKER = "-- Reply above this line --"
MAX_ATTEMPTS = 8
_QUEUED = "outbound_email_ids"


# --- Reply tokens --------------------------------------------------------
# A token names one OutboundEmail and is signed, so nobody can make one up.
# Base32 in lower case: survives mail servers that change the case of an
# address, and fits in "support+<token>@..." (42 characters).


def _key() -> bytes:
    secret = get_settings().jwt_secret.encode()
    return hmac.new(secret, b"email-reply-token", hashlib.sha256).digest()


def reply_token(email_id: uuid.UUID) -> str:
    raw = email_id.bytes
    signature = hmac.new(_key(), raw, hashlib.sha256).digest()[:10]
    return base64.b32encode(raw + signature).decode().rstrip("=").lower()


def read_reply_token(token: str) -> uuid.UUID | None:
    """The email id inside a token, or None if the token is not ours."""
    try:
        data = base64.b32decode(token.upper() + "=" * (-len(token) % 8))
    except ValueError:
        return None
    if len(data) != 26:
        return None
    raw, signature = data[:16], data[16:]
    expected = hmac.new(_key(), raw, hashlib.sha256).digest()[:10]
    if not hmac.compare_digest(signature, expected):
        return None
    return uuid.UUID(bytes=raw)


# --- Queue after commit --------------------------------------------------


def _celery_dispatch(email_id: uuid.UUID) -> None:
    # Imported here: the worker module imports this one.
    from app.worker.tasks import send_ticket_email

    send_ticket_email.delay(str(email_id))


# Tests replace this to catch what would be sent.
dispatch: Callable[[uuid.UUID], None] = _celery_dispatch


@event.listens_for(Session, "after_commit")
def _hand_over(session: Session) -> None:
    for email_id in session.info.pop(_QUEUED, []):
        try:
            dispatch(email_id)
        except Exception:  # noqa: BLE001 - the sweep sends it later
            logger.exception("Could not queue email %s; the sweep will retry", email_id)


@event.listens_for(Session, "after_rollback")
def _forget(session: Session) -> None:
    session.info.pop(_QUEUED, None)


def _domain() -> str:
    return get_settings().support_email.rpartition("@")[2]


def queue(
    db: Session,
    *,
    to: User,
    ticket: Ticket,
    subject: str,
    body: str,
    visibility: MessageVisibility = MessageVisibility.PUBLIC,
) -> OutboundEmail | None:
    """Write one email to send after the commit. Never internal to customers."""
    if visibility == MessageVisibility.INTERNAL and to.role == UserRole.CUSTOMER:
        return None
    if not to.is_active:
        return None
    email = OutboundEmail(
        ticket_id=ticket.id,
        user_id=to.id,
        to_address=to.email,
        subject=f"[{ticket.display_number}] {subject}"[:300],
        body=body,
        visibility=visibility,
        message_id=make_msgid(domain=_domain()).strip("<>"),
    )
    db.add(email)
    db.flush()
    db.info.setdefault(_QUEUED, []).append(email.id)
    return email


# --- Sending (the worker) ------------------------------------------------


def build_message(email: OutboundEmail) -> EmailMessage:
    settings = get_settings()
    token = reply_token(email.id)
    local, _, domain = settings.support_email.partition("@")
    ticket = email.ticket
    message = EmailMessage()
    message["From"] = settings.mail_from
    # Headers are one line. Older rows may hold names or titles with breaks.
    name = " ".join(email.user.full_name.split())
    message["To"] = formataddr((name, email.to_address))
    message["Reply-To"] = f"{local}+{token}@{domain}"
    message["Subject"] = " ".join(email.subject.split())
    message["Message-ID"] = f"<{email.message_id}>"
    # The same made-up parent for every email of a ticket: mail apps show
    # them as one conversation.
    thread = f"<ticket-{ticket.id}@{domain}>"
    message["In-Reply-To"] = thread
    message["References"] = thread
    # RFC 3834: we are automatic. Polite auto-responders do not answer us.
    message["Auto-Submitted"] = "auto-generated"
    message["X-Auto-Response-Suppress"] = "All"
    link = f"{settings.web_base_url}/tickets/{ticket.id}"
    message.set_content(
        f"{REPLY_MARKER}\n\n{email.body}\n\nOpen the ticket: {link}\n\n"
        f"Reply to this email to answer on {ticket.display_number}.\n[ref:{token}]\n"
    )
    return message


def deliver(
    db: Session, email_id: uuid.UUID, send: Callable[[EmailMessage], None]
) -> bool:
    """Send one waiting email. False if it was sent already or is not ours to send.

    The row is locked while sending (SKIP LOCKED): if the same email is queued
    twice, the second worker skips it instead of sending it again.
    """
    email = db.scalar(
        select(OutboundEmail)
        .where(OutboundEmail.id == email_id)
        .with_for_update(skip_locked=True)
    )
    if email is None or email.status != EmailStatus.PENDING:
        db.rollback()
        return False
    if (
        email.visibility == MessageVisibility.INTERNAL
        and email.user.role == UserRole.CUSTOMER
    ):  # never, even if a bug wrote such a row
        email.status = EmailStatus.FAILED
        email.last_error = "Internal email to a customer: blocked."
        db.commit()
        return False
    try:
        message = build_message(email)
    except ValueError as error:  # trying again would fail the same way
        logger.error("Cannot build email %s: %s", email.id, error)
        email.status = EmailStatus.FAILED
        email.last_error = f"Could not build the email: {error}"[:2000]
        db.commit()
        return False
    try:
        send(message)
    except Exception:
        db.rollback()
        raise
    email.status = EmailStatus.SENT
    email.attempts += 1
    email.sent_at = clock.utcnow()
    db.commit()
    return True


def record_failure(
    db: Session, email_id: uuid.UUID, error: str, *, final: bool
) -> None:
    email = db.get(OutboundEmail, email_id)
    if email is None or email.status != EmailStatus.PENDING:
        return
    email.attempts += 1
    email.last_error = error[:2000]
    if final:
        email.status = EmailStatus.FAILED
    db.commit()


def waiting_ids(db: Session, older_than: timedelta) -> list[uuid.UUID]:
    """Emails still waiting after a while: their hand-over may have failed."""
    cutoff = clock.utcnow() - older_than
    return list(
        db.scalars(
            select(OutboundEmail.id)
            .where(
                OutboundEmail.status == EmailStatus.PENDING,
                OutboundEmail.created_at < cutoff,
                OutboundEmail.attempts < MAX_ATTEMPTS,
            )
            .order_by(OutboundEmail.created_at)
            .limit(500)
        )
    )
