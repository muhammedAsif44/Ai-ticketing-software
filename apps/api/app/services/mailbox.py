"""Read new mail from the support mailbox over IMAP (started by Celery beat).

An email is marked as read only after it was handled and saved. If handling
fails it stays unread and is tried again on the next run; the Message-ID
check in email_in makes sure a retried email is never added twice.
"""

import imaplib
import logging
import re
from collections.abc import Callable
from typing import Any, Protocol, cast

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_SIZE = re.compile(rb"RFC822\.SIZE (\d+)")


class Mailbox(Protocol):
    """The parts of imaplib.IMAP4 this module uses (tests pass a fake)."""

    def select(
        self, mailbox: str = ..., readonly: bool = ...
    ) -> tuple[str, list[Any]]: ...

    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]: ...


def connect() -> imaplib.IMAP4:
    settings = get_settings()
    host = settings.imap_host or ""
    imap = (
        imaplib.IMAP4_SSL(host, settings.imap_port, timeout=30)
        if settings.imap_ssl
        else imaplib.IMAP4(host, settings.imap_port, timeout=30)
    )
    imap.login(settings.imap_username or "", settings.imap_password or "")
    return imap


def _raw(parts: list[Any]) -> bytes | None:
    """The email bytes in a FETCH answer: [(b"1 (UID 7 BODY[] {n}", data), b")"]."""
    for part in parts:
        if isinstance(part, tuple):
            item = cast(tuple[object, ...], part)
            if len(item) == 2 and isinstance(item[1], bytes):
                return item[1]
    return None


def _size(mailbox: Mailbox, uid: str) -> int:
    """The email's size in bytes, 0 if the server does not say."""
    _, parts = mailbox.uid("FETCH", uid, "(RFC822.SIZE)")
    for part in parts:
        if isinstance(part, bytes) and (found := _SIZE.search(part)):
            return int(found[1])
    return 0


def poll(
    mailbox: Mailbox,
    handle: Callable[[bytes], None],
    folder: str,
    *,
    max_bytes: int,
    too_large: Callable[[bytes], None],
) -> int:
    """Handle every unread email; return how many were handled.

    An email over max_bytes is not downloaded: too_large gets its headers.
    """
    status, _ = mailbox.select(folder)
    if status != "OK":
        raise RuntimeError(f"Cannot open mail folder {folder!r}.")
    status, data = mailbox.uid("SEARCH", "UNSEEN")
    if status != "OK" or not data or not data[0]:
        return 0
    handled = 0
    for uid in bytes(data[0]).decode().split():
        big = _size(mailbox, uid) > max_bytes
        wanted = "(BODY.PEEK[HEADER])" if big else "(BODY.PEEK[])"
        status, parts = mailbox.uid("FETCH", uid, wanted)
        raw = _raw(parts) if status == "OK" else None
        if raw is None:
            logger.warning("Could not fetch email %s", uid)
            continue
        try:
            (too_large if big else handle)(raw)
        except Exception:
            logger.exception("Could not handle email %s; it stays unread", uid)
            continue
        mailbox.uid("STORE", uid, "+FLAGS", "(\\Seen)")
        handled += 1
    return handled
