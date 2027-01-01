"""categories priority matrix ticket numbers

Reviewed by hand. Adds five tables, and ticket columns that are nullable or
have a default, so the previous release keeps working on this database.
Changes to existing rows:
- request_type is filled from type. The type column stays until a later release.
- number_year is the year each ticket was raised, in the configured time zone.
- Working hours move from Asia/Kolkata (the old default) to Asia/Dubai. Any
  other time zone was chosen by someone and is kept.
Priorities of existing tickets do not change.
Downgrade loses the new lists and what tickets say about them. It does not
put the time zone back.

Revision ID: 0009
Revises: 0008
Create Date: 2027-01-01 14:05:04.612364

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# impact, urgency, priority
DEFAULT_MATRIX = (
    ("HIGH", "HIGH", "CRITICAL"),
    ("HIGH", "MEDIUM", "HIGH"),
    ("HIGH", "LOW", "MEDIUM"),
    ("MEDIUM", "HIGH", "HIGH"),
    ("MEDIUM", "MEDIUM", "MEDIUM"),
    ("MEDIUM", "LOW", "LOW"),
    ("LOW", "HIGH", "MEDIUM"),
    ("LOW", "MEDIUM", "LOW"),
    ("LOW", "LOW", "LOW"),
)


def _fill_data() -> None:
    matrix = sa.table(
        "priority_matrix",
        sa.column("impact", sa.String),
        sa.column("urgency", sa.String),
        sa.column("priority", sa.String),
    )
    op.bulk_insert(
        matrix,
        [
            {"impact": impact, "urgency": urgency, "priority": priority}
            for impact, urgency, priority in DEFAULT_MATRIX
        ],
    )
    # First the time zone: the year below uses it.
    op.execute(
        "UPDATE business_hours SET timezone = 'Asia/Dubai' "
        "WHERE timezone = 'Asia/Kolkata'"
    )
    op.execute(
        "UPDATE tickets SET "
        "request_type = CASE type "
        "WHEN 'BUG' THEN 'INCIDENT' "
        "WHEN 'FEATURE_REQUEST' THEN 'SERVICE_REQUEST' "
        "ELSE 'QUESTION' END, "
        "number_year = EXTRACT(year FROM created_at AT TIME ZONE "
        "COALESCE((SELECT timezone FROM business_hours WHERE id = 1), 'Asia/Dubai'))"
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "categories",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name_ar", sa.String(length=200), nullable=False),
        sa.Column(
            "sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categories")),
    )
    op.create_index(
        "uq_categories_name_lower",
        "categories",
        [sa.literal_column("lower(name)")],
        unique=True,
    )
    op.create_table(
        "issue_types",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name_ar", sa.String(length=200), nullable=False),
        sa.Column(
            "sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issue_types")),
    )
    op.create_index(
        "uq_issue_types_name_lower",
        "issue_types",
        [sa.literal_column("lower(name)")],
        unique=True,
    )
    op.create_table(
        "priority_matrix",
        sa.Column(
            "impact",
            sa.Enum(
                "HIGH",
                "MEDIUM",
                "LOW",
                name="matrix_impact",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "urgency",
            sa.Enum(
                "HIGH",
                "MEDIUM",
                "LOW",
                name="matrix_urgency",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column(
            "priority",
            sa.Enum(
                "CRITICAL",
                "HIGH",
                "MEDIUM",
                "LOW",
                name="matrix_priority",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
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
        sa.PrimaryKeyConstraint("impact", "urgency", name=op.f("pk_priority_matrix")),
    )
    op.create_table(
        "services",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name_ar", sa.String(length=200), nullable=False),
        sa.Column(
            "sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_services")),
    )
    op.create_index(
        "uq_services_name_lower",
        "services",
        [sa.literal_column("lower(name)")],
        unique=True,
    )
    op.create_table(
        "subcategories",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("name_ar", sa.String(length=200), nullable=False),
        sa.Column(
            "sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False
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
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_subcategories_category_id_categories"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subcategories")),
        sa.UniqueConstraint(
            "id", "category_id", name=op.f("uq_subcategories_id_category_id")
        ),
    )
    op.create_index(
        "uq_subcategories_category_id_name_lower",
        "subcategories",
        ["category_id", sa.literal_column("lower(name)")],
        unique=True,
    )
    op.add_column(
        "tickets",
        sa.Column(
            "number_year",
            sa.SmallInteger(),
            server_default=sa.text("EXTRACT(year FROM now())"),
            nullable=False,
        ),
    )
    op.add_column(
        "tickets",
        sa.Column(
            "request_type",
            sa.Enum(
                "INCIDENT",
                "SERVICE_REQUEST",
                "QUESTION",
                name="ticket_request_type",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="QUESTION",
            nullable=False,
        ),
    )
    op.add_column("tickets", sa.Column("category_id", sa.Uuid(), nullable=True))
    op.add_column("tickets", sa.Column("subcategory_id", sa.Uuid(), nullable=True))
    op.add_column("tickets", sa.Column("service_id", sa.Uuid(), nullable=True))
    op.add_column("tickets", sa.Column("issue_type_id", sa.Uuid(), nullable=True))
    op.add_column(
        "tickets",
        sa.Column(
            "impact",
            sa.Enum(
                "HIGH",
                "MEDIUM",
                "LOW",
                name="ticket_impact",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
    )
    op.add_column(
        "tickets",
        sa.Column(
            "urgency",
            sa.Enum(
                "HIGH",
                "MEDIUM",
                "LOW",
                name="ticket_urgency",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
    )
    op.add_column(
        "tickets",
        sa.Column(
            "priority_overridden",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "tickets",
        sa.Column("priority_override_reason", sa.String(length=500), nullable=True),
    )
    op.create_index(
        op.f("ix_tickets_category_id"), "tickets", ["category_id"], unique=False
    )
    op.create_index(
        op.f("ix_tickets_issue_type_id"), "tickets", ["issue_type_id"], unique=False
    )
    op.create_index(
        op.f("ix_tickets_service_id"), "tickets", ["service_id"], unique=False
    )
    op.create_index(
        op.f("ix_tickets_subcategory_id"), "tickets", ["subcategory_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_tickets_category_id_categories"),
        "tickets",
        "categories",
        ["category_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_tickets_service_id_services"),
        "tickets",
        "services",
        ["service_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_tickets_subcategory_id_subcategories"),
        "tickets",
        "subcategories",
        ["subcategory_id", "category_id"],
        ["id", "category_id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_tickets_issue_type_id_issue_types"),
        "tickets",
        "issue_types",
        ["issue_type_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        op.f("ck_tickets_subcategory_needs_category"),
        "tickets",
        "subcategory_id IS NULL OR category_id IS NOT NULL",
    )
    op.create_check_constraint(
        op.f("ck_tickets_impact_with_urgency"),
        "tickets",
        "(impact IS NULL) = (urgency IS NULL)",
    )
    op.create_check_constraint(
        op.f("ck_tickets_override_has_reason"),
        "tickets",
        "priority_overridden = (priority_override_reason IS NOT NULL)",
    )
    _fill_data()


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("ck_tickets_override_has_reason"), "tickets", type_="check")
    op.drop_constraint(op.f("ck_tickets_impact_with_urgency"), "tickets", type_="check")
    op.drop_constraint(
        op.f("ck_tickets_subcategory_needs_category"), "tickets", type_="check"
    )
    op.drop_constraint(
        op.f("fk_tickets_issue_type_id_issue_types"), "tickets", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_tickets_subcategory_id_subcategories"), "tickets", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_tickets_service_id_services"), "tickets", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("fk_tickets_category_id_categories"), "tickets", type_="foreignkey"
    )
    op.drop_index(op.f("ix_tickets_subcategory_id"), table_name="tickets")
    op.drop_index(op.f("ix_tickets_service_id"), table_name="tickets")
    op.drop_index(op.f("ix_tickets_issue_type_id"), table_name="tickets")
    op.drop_index(op.f("ix_tickets_category_id"), table_name="tickets")
    op.drop_column("tickets", "priority_override_reason")
    op.drop_column("tickets", "priority_overridden")
    op.drop_column("tickets", "urgency")
    op.drop_column("tickets", "impact")
    op.drop_column("tickets", "issue_type_id")
    op.drop_column("tickets", "service_id")
    op.drop_column("tickets", "subcategory_id")
    op.drop_column("tickets", "category_id")
    op.drop_column("tickets", "request_type")
    op.drop_column("tickets", "number_year")
    op.drop_index("uq_subcategories_category_id_name_lower", table_name="subcategories")
    op.drop_table("subcategories")
    op.drop_index("uq_services_name_lower", table_name="services")
    op.drop_table("services")
    op.drop_table("priority_matrix")
    op.drop_index("uq_issue_types_name_lower", table_name="issue_types")
    op.drop_table("issue_types")
    op.drop_index("uq_categories_name_lower", table_name="categories")
    op.drop_table("categories")
