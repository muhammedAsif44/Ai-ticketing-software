"""Create the first admin of a new installation. Everyone else is invited
from inside the app.

Run: python -m app.create_admin you@company.com "Your Name"
It asks for the password, so it is never saved in the command history.
"""

import argparse
import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import User
from app.models.enums import UserRole
from app.schemas.auth import Password
from app.schemas.customer import Name


def create_admin(db: Session, email: str, full_name: str, password: str) -> User:
    """Raises ValueError with a readable message if anything is not allowed."""
    try:
        email = TypeAdapter(EmailStr).validate_python(email)
        full_name = TypeAdapter(Name).validate_python(full_name)
        TypeAdapter(Password).validate_python(password)
    except ValidationError as error:
        # Only the messages: the full error would print what was typed.
        raise ValueError("; ".join(e["msg"] for e in error.errors())) from None
    existing = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if existing is not None:
        raise ValueError("A user with this email already exists.")
    user = User(
        email=email,
        full_name=full_name,
        role=UserRole.ADMIN,
        password_hash=hash_password(password),
    )
    db.add(user)
    db.commit()
    return user


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin user.")
    parser.add_argument("email")
    parser.add_argument("full_name")
    args = parser.parse_args()
    password = getpass.getpass("Password (at least 12 characters): ")
    if getpass.getpass("Type it again: ") != password:
        raise SystemExit("The passwords do not match.")
    with SessionLocal() as db:
        try:
            create_admin(db, args.email, args.full_name, password)
        except ValueError as error:
            raise SystemExit(str(error)) from None
    print("Admin created. You can sign in now.")


if __name__ == "__main__":
    main()
