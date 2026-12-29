"""email in and out: outbound_emails and inbound_emails

Reviewed by hand: two new tables only, no change to an existing table, so it is
safe to run while the app is up. outbound_emails holds every ticket email
waiting for (or done by) the worker; inbound_emails holds every email read
from the support mailbox, unique by Message-ID so none is handled twice.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-28 18:41:37.571227

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "inbound_emails",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("dedupe_key", sa.String(length=255), nullable=False),
        sa.Column("message_id", sa.String(length=255), nullable=True),
        sa.Column("from_address", sa.String(length=320), nullable=False),
        sa.Column("from_name", sa.String(length=200), nullable=True),
        sa.Column("subject", sa.String(length=300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "REPLY_ADDED",
                "TICKET_CREATED",
                "NEEDS_REVIEW",
                "IGNORED",
                "REJECTED",
                "DISMISSED",
                name="inbound_email_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("reason", sa.String(length=300), nullable=True),
        sa.Column("sender_id", sa.Uuid(), nullable=True),
        sa.Column("ticket_id", sa.Uuid(), nullable=True),
        sa.Column("handled_by_id", sa.Uuid(), nullable=True),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["handled_by_id"],
            ["users.id"],
            name=op.f("fk_inbound_emails_handled_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"],
            ["users.id"],
            name=op.f("fk_inbound_emails_sender_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_inbound_emails_ticket_id_tickets"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inbound_emails")),
        sa.UniqueConstraint("dedupe_key", name=op.f("uq_inbound_emails_dedupe_key")),
    )
    op.create_index(
        op.f("ix_inbound_emails_from_address_created_at"),
        "inbound_emails",
        ["from_address", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inbound_emails_message_id"),
        "inbound_emails",
        ["message_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inbound_emails_sender_id"),
        "inbound_emails",
        ["sender_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inbound_emails_status_created_at"),
        "inbound_emails",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inbound_emails_ticket_id"),
        "inbound_emails",
        ["ticket_id"],
        unique=False,
    )
    op.create_table(
        "outbound_emails",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("ticket_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("to_address", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "visibility",
            sa.Enum(
                "PUBLIC",
                "INTERNAL",
                name="outbound_email_visibility",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("message_id", sa.String(length=255), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "SENT",
                "FAILED",
                name="outbound_email_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column(
            "attempts", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["tickets.id"],
            name=op.f("fk_outbound_emails_ticket_id_tickets"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_outbound_emails_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_outbound_emails")),
        sa.UniqueConstraint("message_id", name=op.f("uq_outbound_emails_message_id")),
    )
    op.create_index(
        op.f("ix_outbound_emails_status_created_at"),
        "outbound_emails",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_outbound_emails_ticket_id"),
        "outbound_emails",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_outbound_emails_user_id"), "outbound_emails", ["user_id"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_outbound_emails_user_id"), table_name="outbound_emails")
    op.drop_index(op.f("ix_outbound_emails_ticket_id"), table_name="outbound_emails")
    op.drop_index(
        op.f("ix_outbound_emails_status_created_at"), table_name="outbound_emails"
    )
    op.drop_table("outbound_emails")
    op.drop_index(op.f("ix_inbound_emails_ticket_id"), table_name="inbound_emails")
    op.drop_index(
        op.f("ix_inbound_emails_status_created_at"), table_name="inbound_emails"
    )
    op.drop_index(op.f("ix_inbound_emails_sender_id"), table_name="inbound_emails")
    op.drop_index(op.f("ix_inbound_emails_message_id"), table_name="inbound_emails")
    op.drop_index(
        op.f("ix_inbound_emails_from_address_created_at"), table_name="inbound_emails"
    )
    op.drop_table("inbound_emails")
