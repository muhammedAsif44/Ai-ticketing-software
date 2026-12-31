"""Send plain-text email over SMTP. Locally this goes to Mailpit."""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def send_message(message: EmailMessage) -> None:
    """Hand one email to the SMTP server. Raises when that fails (to retry)."""
    settings = get_settings()
    if message["From"] is None:
        message["From"] = settings.mail_from
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_username and settings.smtp_password:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)


def send_email(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        send_message(message)
    except (OSError, smtplib.SMTPException):
        # Runs after the response was sent (background task): log, do not crash.
        # No address: logs must not collect personal data.
        logger.exception("Could not send email %r", subject)
