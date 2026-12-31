"""The IMAP poller: handles unread mail and marks it read only when done."""

from collections.abc import Callable
from typing import Any

from app.services import mailbox


def _never(raw: bytes) -> None:
    raise AssertionError("no email here is too large")


def _poll(box: "FakeMailbox", handle: Callable[[bytes], None], folder: str) -> int:
    return mailbox.poll(box, handle, folder, max_bytes=1000, too_large=_never)


class FakeMailbox:
    """Enough of imaplib.IMAP4 for poll(): SEARCH, FETCH and STORE by UID."""

    def __init__(self, emails: dict[str, bytes]) -> None:
        self.unread = dict(emails)
        self.selected: str | None = None

    def select(
        self, mailbox: str = "INBOX", readonly: bool = False
    ) -> tuple[str, list[Any]]:
        self.selected = mailbox
        return "OK", [b"2"]

    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]:
        if command == "SEARCH":
            return "OK", [" ".join(self.unread).encode()]
        if command == "FETCH":
            uid = args[0]
            if args[1] == "(RFC822.SIZE)":
                size = len(self.unread[uid])
                return "OK", [f"{uid} (UID {uid} RFC822.SIZE {size})".encode()]
            return "OK", [
                (f"{uid} (UID {uid} BODY[] {{9}}".encode(), self.unread[uid]),
                b")",
            ]
        if command == "STORE":
            assert args[1:] == ("+FLAGS", "(\\Seen)")
            self.unread.pop(args[0])
            return "OK", []
        raise AssertionError(command)


def test_poll_handles_unread_mail_and_marks_it_read() -> None:
    box = FakeMailbox({"7": b"first", "8": b"second"})
    seen: list[bytes] = []
    assert _poll(box, seen.append, "Support") == 2
    assert seen == [b"first", b"second"]
    assert box.selected == "Support"
    assert box.unread == {}


def test_a_failing_email_stays_unread_for_the_next_run() -> None:
    box = FakeMailbox({"7": b"bad", "8": b"good"})

    def handle(raw: bytes) -> None:
        if raw == b"bad":
            raise ValueError("broken")

    assert _poll(box, handle, "INBOX") == 1
    assert box.unread == {"7": b"bad"}


def test_nothing_new() -> None:
    assert _poll(FakeMailbox({}), _never, "INBOX") == 0


def test_a_too_large_email_is_not_downloaded_in_full() -> None:
    box = FakeMailbox({"7": b"x" * 2000})
    skipped: list[bytes] = []
    handled = mailbox.poll(
        box, _never, "INBOX", max_bytes=1000, too_large=skipped.append
    )
    assert handled == 1 and len(skipped) == 1
    assert box.unread == {}
