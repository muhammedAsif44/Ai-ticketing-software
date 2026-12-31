"""The background jobs. Each opens its own database session."""

import logging
import smtplib
import uuid
from datetime import timedelta
from functools import partial

from celery import Task

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.email import send_message
from app.services import email_in, email_out, mailbox
from app.services.storage import get_storage
from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)

# Errors worth trying again: the mail server was down or said "later".
RETRY_ON = (OSError, smtplib.SMTPException)


@celery_app.task(
    bind=True,
    name="app.worker.tasks.send_ticket_email",
    max_retries=email_out.MAX_ATTEMPTS - 1,
)
def send_ticket_email(self: Task[[str], None], email_id: str) -> None:
    """Send one ticket email. Retries with growing waits (30 s up to 10 min)."""
    key = uuid.UUID(email_id)
    with SessionLocal() as db:
        try:
            email_out.deliver(db, key, send_message)
        except RETRY_ON as error:
            retries = self.request.retries
            final = retries >= email_out.MAX_ATTEMPTS - 1
            email_out.record_failure(db, key, repr(error), final=final)
            if final:
                # The error text can hold the address; it is kept in the database.
                logger.error("Gave up on email %s: %s", email_id, type(error).__name__)
                return
            raise self.retry(exc=error, countdown=min(600, 30 * 2**retries)) from error


@celery_app.task(name="app.worker.tasks.resend_waiting_emails")
def resend_waiting_emails() -> int:
    """Queue again emails still waiting after 5 minutes (a lost hand-over)."""
    with SessionLocal() as db:
        ids = email_out.waiting_ids(db, timedelta(minutes=5))
    for email_id in ids:
        send_ticket_email.delay(str(email_id))
    return len(ids)


def _handle(raw: bytes, *, too_large: bool = False) -> None:
    with SessionLocal() as db:
        email_in.process(db, get_storage(), raw, too_large=too_large)
        db.commit()


@celery_app.task(name="app.worker.tasks.read_mailbox")
def read_mailbox() -> int:
    """Read the support mailbox. Does nothing when IMAP_HOST is not set."""
    settings = get_settings()
    if not settings.imap_host:
        return 0
    imap = mailbox.connect()
    try:
        return mailbox.poll(
            imap,
            _handle,
            settings.imap_folder,
            max_bytes=settings.inbound_max_bytes,
            too_large=partial(_handle, too_large=True),
        )
    finally:
        imap.logout()
