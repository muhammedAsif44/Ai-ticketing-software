"""business hours: working time used for due dates

Reviewed by hand: adds one table and inserts its single row (Monday to
Friday, 09:00-18:00, Asia/Kolkata). No existing table changes. Safe on a
live database.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-28 18:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "business_hours",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("work_days", sa.String(length=7), nullable=False),
        sa.Column("day_start", sa.Time(), nullable=False),
        sa.Column("day_end", sa.Time(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("id = 1", name=op.f("ck_business_hours_single_row")),
        sa.CheckConstraint(
            "day_end > day_start", name=op.f("ck_business_hours_day_ends_after_start")
        ),
        sa.CheckConstraint(
            "work_days ~ '^[1-7]{1,7}$'",
            name=op.f("ck_business_hours_work_days_are_weekdays"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_hours")),
    )
    op.execute(
        "INSERT INTO business_hours (id, timezone, work_days, day_start, day_end) "
        "VALUES (1, 'Asia/Kolkata', '12345', '09:00', '18:00')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("business_hours")
