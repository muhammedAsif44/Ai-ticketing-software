"""organisation departments locations teams

Reviewed by hand. Adds four tables and nullable columns, and makes
tickets.project_id optional, so the previous release keeps working while this
one rolls out. The customer and project tables are left for a later release.
Downgrade fails if tickets without a project exist: restore a backup instead.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-31 16:55:00.846080

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "departments",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_departments")),
    )
    op.create_index(
        "uq_departments_name_lower",
        "departments",
        [sa.literal_column("lower(name)")],
        unique=True,
    )
    op.create_table(
        "locations",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_locations")),
    )
    op.create_index(
        "uq_locations_name_lower",
        "locations",
        [sa.literal_column("lower(name)")],
        unique=True,
    )
    op.create_table(
        "teams",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "description", sa.String(length=500), server_default="", nullable=False
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_teams")),
    )
    op.create_index(
        "uq_teams_name_lower", "teams", [sa.literal_column("lower(name)")], unique=True
    )
    op.create_table(
        "team_members",
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["team_id"],
            ["teams.id"],
            name=op.f("fk_team_members_team_id_teams"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_team_members_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("team_id", "user_id", name=op.f("pk_team_members")),
    )
    op.create_index(
        op.f("ix_team_members_user_id"), "team_members", ["user_id"], unique=False
    )
    op.add_column("tickets", sa.Column("team_id", sa.Uuid(), nullable=True))
    op.add_column("tickets", sa.Column("department_id", sa.Uuid(), nullable=True))
    op.add_column("tickets", sa.Column("location_id", sa.Uuid(), nullable=True))
    op.alter_column("tickets", "project_id", existing_type=sa.UUID(), nullable=True)
    op.create_index(
        op.f("ix_tickets_department_id"), "tickets", ["department_id"], unique=False
    )
    op.create_index(
        op.f("ix_tickets_location_id"), "tickets", ["location_id"], unique=False
    )
    op.create_index(
        op.f("ix_tickets_team_id_status"),
        "tickets",
        ["team_id", "status"],
        unique=False,
    )
    op.create_foreign_key(
        op.f("fk_tickets_team_id_teams"),
        "tickets",
        "teams",
        ["team_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_tickets_department_id_departments"),
        "tickets",
        "departments",
        ["department_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_tickets_location_id_locations"),
        "tickets",
        "locations",
        ["location_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column("users", sa.Column("department_id", sa.Uuid(), nullable=True))
    op.add_column("users", sa.Column("location_id", sa.Uuid(), nullable=True))
    op.create_index(
        op.f("ix_users_department_id"), "users", ["department_id"], unique=False
    )
    op.create_index(
        op.f("ix_users_location_id"), "users", ["location_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_users_department_id_departments"),
        "users",
        "departments",
        ["department_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_users_location_id_locations"),
        "users",
        "locations",
        ["location_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        op.f("fk_users_location_id_locations"), "users", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_users_department_id_departments"), "users", type_="foreignkey"
    )
    op.drop_index(op.f("ix_users_location_id"), table_name="users")
    op.drop_index(op.f("ix_users_department_id"), table_name="users")
    op.drop_column("users", "location_id")
    op.drop_column("users", "department_id")
    op.drop_constraint(
        op.f("fk_tickets_location_id_locations"), "tickets", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_tickets_department_id_departments"), "tickets", type_="foreignkey"
    )
    op.drop_constraint(op.f("fk_tickets_team_id_teams"), "tickets", type_="foreignkey")
    op.drop_index(op.f("ix_tickets_team_id_status"), table_name="tickets")
    op.drop_index(op.f("ix_tickets_location_id"), table_name="tickets")
    op.drop_index(op.f("ix_tickets_department_id"), table_name="tickets")
    op.alter_column("tickets", "project_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("tickets", "location_id")
    op.drop_column("tickets", "department_id")
    op.drop_column("tickets", "team_id")
    op.drop_index(op.f("ix_team_members_user_id"), table_name="team_members")
    op.drop_table("team_members")
    op.drop_index("uq_teams_name_lower", table_name="teams")
    op.drop_table("teams")
    op.drop_index("uq_locations_name_lower", table_name="locations")
    op.drop_table("locations")
    op.drop_index("uq_departments_name_lower", table_name="departments")
    op.drop_table("departments")
