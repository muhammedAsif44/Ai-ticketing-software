"""ticket search: full-text search over title and description

Reviewed by hand: adds a stored generated tsvector column and a GIN index.
Adding a stored column rewrites the tickets table once (it is locked while
that runs: seconds for tens of thousands of rows). Internal notes are not in
the search text, so search can never reveal them to customers.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-28 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEARCH_EXPRESSION = (
    "setweight(to_tsvector('english', coalesce(title, '')), 'A') || "
    "setweight(to_tsvector('english', coalesce(description, '')), 'B')"
)


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "tickets",
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed(SEARCH_EXPRESSION, persisted=True),
            nullable=True,
        ),
    )
    op.create_index(
        op.f("ix_tickets_search_vector"),
        "tickets",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_tickets_search_vector"), table_name="tickets")
    op.drop_column("tickets", "search_vector")
