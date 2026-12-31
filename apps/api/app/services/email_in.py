"""Read one email from the support mailbox and decide what it is.

The checks run in this order; the first that matches decides:
1. Seen before (same Message-ID): skipped, so nothing is added twice.
2. Automatic mail (auto-replies, bounces, lists) or mail we sent: ignored.
3. Failed or missing sender checks (DMARC) or too many emails from one sender: refused.
4. A reply to one of our emails, found by its signed token or Message-ID:
   the sender must be the person we wrote to. Then it joins that ticket.
5. A new email from a known customer contact: a new ticket when the company
   has one active project, otherwise it waits in the review list.
6. Anything else is ignored. Every email is recorded with what was done.
"""

import hashlib
import re
from dataclasses import dataclass
from datetime import timedelta
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import parseaddr
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.models.customer import Contact
from app.models.email import InboundEmail, OutboundEmail
from app.models.enums import (
    InboundStatus,
    MessageVisibility,
    TicketSource,
    TicketType,
    UserRole,
)
from app.models.project import Project
from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.ticket import TicketCreate
from app.services import messages as messages_service
from app.services import tickets as tickets_service
from app.services.access import get_visible_ticket, visible_projects
from app.services.email_out import read_reply_token
from app.services.email_text import html_to_text, reply_part, tidy
from app.services.errors import NotFoundError, RuleError
from app.services.storage import Storage

S = InboundStatus
MAX_TEXT = 20000
_TOKEN = r"[a-z2-7]{42}"
_PLUS_TOKEN = re.compile(rf"\+({_TOKEN})@", re.IGNORECASE)
_REF_TOKEN = re.compile(rf"\[ref:({_TOKEN})\]", re.IGNORECASE)
_MESSAGE_ID = re.compile(r"<([^<>\s]+)>")
_REPLY_PREFIX = re.compile(r"^\s*((re|fwd?|aw|wg|sv)\s*:\s*)+", re.IGNORECASE)
_AUTO_SUBJECT = re.compile(
    r"^(auto(matic)?[ -]?reply|out of (the )?office|autoreply)\b", re.IGNORECASE
)
# Quoted text and comments in a header: they may hold words the sender chose.
_HEADER_NOISE = re.compile(r""""(?:\\.|[^"\\])*"|\([^()]*\)""")
_NO_REPLY = {"mailer-daemon", "postmaster", "noreply", "no-reply", "donotreply"}


@dataclass
class _Thread:
    """The ticket an email answers, and who may answer it."""

    ticket: Ticket
    address: str  # the reply must come from this address
    user: User | None
    visibility: MessageVisibility


def _header(msg: EmailMessage, name: str) -> str:
    return " ".join(str(v) for v in msg.get_all(name, []))


def _ids(value: str) -> list[str]:
    return _MESSAGE_ID.findall(value)


def _text_of(msg: EmailMessage) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        content = cast(str, part.get_content())
    except (LookupError, UnicodeError):  # unknown or broken character set
        payload = part.get_payload(decode=True)
        content = (
            payload.decode("utf-8", "replace") if isinstance(payload, bytes) else ""
        )
    if part.get_content_type() == "text/html":
        return html_to_text(content)
    return tidy(content)


def _automatic(msg: EmailMessage, address: str, subject: str) -> str | None:
    """Why this email was sent by a machine, or None if a person sent it."""
    auto = _header(msg, "Auto-Submitted").strip().lower()
    if auto and auto != "no":
        return "Automatic email (Auto-Submitted)."
    if any(msg.get(h) is not None for h in ("X-Autoreply", "X-Autorespond")):
        return "Automatic reply."
    precedence = (_header(msg, "Precedence") + _header(msg, "X-Precedence")).lower()
    if any(word in precedence for word in ("bulk", "junk", "list", "auto_reply")):
        return "Bulk or mailing list email."
    if msg.get("List-Id") is not None or msg.get("List-Unsubscribe") is not None:
        return "Mailing list email."
    if msg.get_content_type() == "multipart/report" or (
        _header(msg, "Return-Path").strip() == "<>"
    ):
        return "Delivery report (bounce)."
    if address.partition("@")[0] in _NO_REPLY:
        return "Sent from a no-reply address."
    if _AUTO_SUBJECT.match(subject):
        return "Automatic reply."
    return None


def _verified(msg: EmailMessage) -> bool:
    """True when our mail provider says the From address is genuine.

    Without MAIL_AUTH_SERVER (local test mail) nothing is checked. Only the
    first header carrying the provider's name counts: the provider adds its
    header above anything the sender wrote.
    """
    server = (get_settings().mail_auth_server or "").lower()
    if not server:
        return True
    if len(msg.get_all("From", [])) != 1:
        return False
    for value in msg.get_all("Authentication-Results", []):
        name, *results = _HEADER_NOISE.sub(" ", str(value)).lower().split(";")
        if name.split()[:1] != [server]:
            continue
        dmarc = [words[0] for r in results if (words := r.split())]
        found = [word for word in dmarc if word.startswith("dmarc=")]
        return bool(found) and all(word == "dmarc=pass" for word in found)
    return False


def _ours(address: str) -> bool:
    """Sent by this system: answering it could start a mail loop."""
    settings = get_settings()
    support_local, _, support_domain = settings.support_email.lower().partition("@")
    local, _, domain = address.partition("@")
    if address == parseaddr(settings.mail_from)[1].lower():
        return True
    return domain == support_domain and (
        local == support_local or local.startswith(f"{support_local}+")
    )


def _thread(db: Session, msg: EmailMessage, text: str) -> _Thread | None:
    """The ticket this email replies to: signed token first, then Message-ID."""
    tokens: list[str] = []
    for name in ("To", "Cc", "Delivered-To", "X-Original-To", "Envelope-To"):
        tokens += _PLUS_TOKEN.findall(_header(msg, name))
    tokens += _REF_TOKEN.findall(text)
    for token in tokens:
        email_id = read_reply_token(token.lower())
        sent = None if email_id is None else db.get(OutboundEmail, email_id)
        if sent is not None:
            return _Thread(sent.ticket, sent.to_address, sent.user, sent.visibility)
    ids = _ids(_header(msg, "In-Reply-To") + " " + _header(msg, "References"))
    if not ids:
        return None
    sent = db.scalar(
        select(OutboundEmail)
        .where(OutboundEmail.message_id.in_(ids))
        .order_by(OutboundEmail.created_at.desc())
        .limit(1)
    )
    if sent is not None:
        return _Thread(sent.ticket, sent.to_address, sent.user, sent.visibility)
    # A follow-up to the customer's own earlier email that became a ticket.
    earlier = db.scalar(
        select(InboundEmail)
        .where(InboundEmail.message_id.in_(ids), InboundEmail.ticket_id.is_not(None))
        .order_by(InboundEmail.created_at.desc())
        .limit(1)
    )
    if earlier is not None and earlier.ticket is not None:
        return _Thread(
            earlier.ticket,
            earlier.from_address,
            earlier.sender,
            MessageVisibility.PUBLIC,
        )
    return None


def _add_reply(
    db: Session, storage: Storage, row: InboundEmail, thread: _Thread, text: str
) -> None:
    if row.from_address != thread.address.lower():
        row.status, row.reason = S.REJECTED, "Not sent by the person we emailed."
        return
    user = thread.user
    if user is None or not user.is_active:
        row.status, row.reason = S.REJECTED, "The sender has no active account."
        return
    row.sender_id = user.id
    ticket = thread.ticket
    for _ in range(5):  # a merged ticket's replies go where it was merged
        if ticket.merged_into is None:
            break
        ticket = ticket.merged_into
    row.ticket_id = ticket.id
    if get_visible_ticket(db, user, ticket.id) is None:
        row.status, row.reason = S.REJECTED, "The sender can no longer see this ticket."
        return
    visibility = (
        thread.visibility
        if user.role != UserRole.CUSTOMER
        else MessageVisibility.PUBLIC
    )
    if not messages_service.may_post(user, visibility):
        row.status, row.reason = S.REJECTED, "The sender may not post on this ticket."
        return
    body = reply_part(text)
    if not body:
        row.status, row.reason = S.IGNORED, "The reply had no text of its own."
        return
    try:
        with db.begin_nested():
            messages_service.add_message(
                db,
                storage,
                user,
                ticket,
                body=body[:MAX_TEXT],
                visibility=visibility,
                mention_ids=[],
                files=[],
            )
    except (RuleError, NotFoundError) as error:
        row.status, row.reason = S.REJECTED, str(error)[:300]
        return
    row.status = S.REPLY_ADDED


def ticket_title(subject: str) -> str:
    title = " ".join(_REPLY_PREFIX.sub("", subject).split())
    return (title or "(no subject)")[:200]


def company_projects(db: Session, contact: User) -> list[Project]:
    """Active projects of the contact's company that take tickets."""
    return list(
        db.scalars(
            visible_projects(contact).where(Project.is_active).order_by(Project.name)
        )
    )


def open_ticket(
    db: Session, contact: User, project: Project, row: InboundEmail
) -> Ticket:
    description = reply_part(row.body) or row.body or row.subject or "(no text)"
    ticket = tickets_service.create_ticket(
        db,
        contact,
        TicketCreate(
            project_id=project.id,
            title=ticket_title(row.subject),
            description=description[:MAX_TEXT],
            type=TicketType.SUPPORT_QUESTION,
        ),
        source=TicketSource.EMAIL,
    )
    row.status, row.reason, row.ticket_id = S.TICKET_CREATED, None, ticket.id
    return ticket


def _new_email(db: Session, row: InboundEmail) -> None:
    user = db.scalar(select(User).where(func.lower(User.email) == row.from_address))
    if user is None or not user.is_active:
        row.status, row.reason = S.IGNORED, "Unknown sender."
        return
    row.sender_id = user.id
    is_contact = db.scalar(select(Contact.id).where(Contact.user_id == user.id))
    if user.role != UserRole.CUSTOMER or is_contact is None:
        row.status, row.reason = S.IGNORED, "Only customer contacts can raise tickets."
        return
    projects = company_projects(db, user)
    if len(projects) == 1:
        open_ticket(db, user, projects[0], row)
        return
    row.status = S.NEEDS_REVIEW
    row.reason = (
        "Choose the project for this email."
        if projects
        else "The company has no active project."
    )


def process(
    db: Session, storage: Storage, raw: bytes, *, too_large: bool = False
) -> InboundEmail | None:
    """Handle one raw email. None when the same email was handled before.

    too_large: raw holds only the headers; the email is recorded and skipped.
    """
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    found = _ids(_header(msg, "Message-ID"))
    message_id = found[0][:255] if found else None
    dedupe_key = message_id or f"sha256:{hashlib.sha256(raw).hexdigest()}"
    if db.scalar(select(InboundEmail.id).where(InboundEmail.dedupe_key == dedupe_key)):
        return None
    name, address = parseaddr(_header(msg, "From"))
    address = address.strip().lower()
    subject = _header(msg, "Subject").strip()
    text = _text_of(msg)
    settings = get_settings()
    recent = db.scalar(
        select(func.count())
        .select_from(InboundEmail)
        .where(
            InboundEmail.from_address == address,
            InboundEmail.created_at > clock.utcnow() - timedelta(hours=1),
        )
    )
    row = InboundEmail(
        dedupe_key=dedupe_key,
        message_id=message_id,
        from_address=address[:320],
        from_name=name.strip()[:200] or None,
        subject=subject[:300],
        body=text[:MAX_TEXT],
        status=S.IGNORED,
    )
    try:  # claim the email first: a second worker with it stops here
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        return None

    automatic = _automatic(msg, address, subject)
    if too_large:
        row.reason = "The email is too large."
    elif not address:
        row.reason = "No sender address."
    elif _ours(address):
        row.reason = "Sent by this system (mail loop)."
    elif automatic:
        row.reason = automatic
    elif "dmarc=fail" in _header(msg, "Authentication-Results").lower() or not (
        _verified(msg)
    ):
        row.status, row.reason = S.REJECTED, "The sender could not be verified."
    elif (recent or 0) >= settings.inbound_per_sender_hour:
        row.reason = "Too many emails from this sender in the last hour."
    elif (thread := _thread(db, msg, text)) is not None:
        _add_reply(db, storage, row, thread, text)
    else:
        _new_email(db, row)
    db.flush()
    return row
