"""staff roles: custom roles for staff, and users.staff_role_id

Reviewed by hand: adds one table, and one nullable column on users with a
foreign key, an index and a CHECK. The column starts empty for every
existing row, so the CHECK passes and no data changes. Safe on a live
database.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-28 17:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "staff_roles",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column(
            "description", sa.String(length=300), server_default="", nullable=False
        ),
        sa.Column(
            "ticket_scope",
            sa.Enum(
                "TEAM",
                "ALL",
                name="staff_role_ticket_scope",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="TEAM",
            nullable=False,
        ),
        sa.Column(
            "permissions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_roles")),
    )
    op.create_index(
        "uq_staff_roles_name_lower",
        "staff_roles",
        [sa.literal_column("lower(name)")],
        unique=True,
    )
    op.add_column("users", sa.Column("staff_role_id", sa.Uuid(), nullable=True))
    op.create_index(
        op.f("ix_users_staff_role_id"), "users", ["staff_role_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_users_staff_role_id_staff_roles"),
        "users",
        "staff_roles",
        ["staff_role_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        op.f("ck_users_staff_role_only_for_agents"),
        "users",
        "role = 'AGENT' OR staff_role_id IS NULL",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("ck_users_staff_role_only_for_agents"), "users", type_="check"
    )
    op.drop_constraint(
        op.f("fk_users_staff_role_id_staff_roles"), "users", type_="foreignkey"
    )
    op.drop_index(op.f("ix_users_staff_role_id"), table_name="users")
    op.drop_column("users", "staff_role_id")
    op.drop_index("uq_staff_roles_name_lower", table_name="staff_roles")
    op.drop_table("staff_roles")
