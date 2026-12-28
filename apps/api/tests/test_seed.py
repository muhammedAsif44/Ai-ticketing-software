from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Customer, Message, Ticket, User
from app.models.enums import MessageVisibility, UserRole
from app.seed import seed


def _count(db: Session, model: type[object]) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_seed_adds_sample_data_once(db: Session) -> None:
    assert seed(db) is True

    roles = dict(
        db.execute(select(User.role, func.count()).group_by(User.role)).tuples().all()
    )
    assert roles == {UserRole.ADMIN: 1, UserRole.AGENT: 2, UserRole.CUSTOMER: 2}
    assert _count(db, Customer) == 2
    assert _count(db, Ticket) == 10
    internal = db.scalar(
        select(func.count())
        .select_from(Message)
        .where(Message.visibility == MessageVisibility.INTERNAL)
    )
    assert internal == 1

    # Second run changes nothing.
    assert seed(db) is False
    assert _count(db, Ticket) == 10
