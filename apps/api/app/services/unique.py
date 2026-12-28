"""Turn a unique-index clash into a clear error."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.services.errors import ConflictError


@contextmanager
def unique_or_raise(db: Session, error: ConflictError) -> Generator[None]:
    """Add or change rows inside this block; if a unique index refuses them,
    raise `error` instead of a database error.

        with unique_or_raise(db, ConflictError("Name taken.")):
            db.add(customer)

    Services check for duplicates first, but two requests at the same moment
    can both pass that check. The database index is the real guard. The
    block runs in a SAVEPOINT, so the session stays usable after a clash.
    Make the changes inside the block: anything changed before it is saved
    when the SAVEPOINT starts, outside its protection.
    """
    try:
        with db.begin_nested():
            yield
            db.flush()
    except IntegrityError:
        raise error from None
