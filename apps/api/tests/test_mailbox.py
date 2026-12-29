"""The IMAP poller: handles unread mail and marks it read only when done."""

from typing import Any

from app.services import mailbox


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
    assert mailbox.poll(box, seen.append, "Support") == 2
    assert seen == [b"first", b"second"]
    assert box.selected == "Support"
    assert box.unread == {}


def test_a_failing_email_stays_unread_for_the_next_run() -> None:
    box = FakeMailbox({"7": b"bad", "8": b"good"})

    def handle(raw: bytes) -> None:
        if raw == b"bad":
            raise ValueError("broken")

    assert mailbox.poll(box, handle, "INBOX") == 1
    assert box.unread == {"7": b"bad"}


def test_nothing_new() -> None:
    assert mailbox.poll(FakeMailbox({}), lambda raw: None, "INBOX") == 0
