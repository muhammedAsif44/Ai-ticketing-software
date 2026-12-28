"""Staff and customer user accounts (admin work). No HTTP code here."""

from sqlalchemy.orm import Session

from app.models import User
from app.services.auth import end_all_sessions


def set_active(db: Session, user: User, active: bool) -> None:
    """Turn sign-in on or off. Turning it off also signs them out everywhere."""
    user.is_active = active
    if not active:
        end_all_sessions(db, user.id)
