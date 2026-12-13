"""viaggi, membri e audit log

Seconda migrazione della v0.1: viaggi con link di invito, membri con ruoli e stato di
partecipazione, storico immutabile delle operazioni.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13 17:32:59.855257

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trips",
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("destination", sa.String(length=150), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "base_currency", sa.CHAR(length=3), server_default=sa.text("'EUR'"), nullable=False
        ),
        sa.Column(
            "budget_visibility",
            sa.String(length=20),
            server_default=sa.text("'PRIVATE'"),
            nullable=False,
        ),
        sa.Column(
            "status", sa.String(length=20), server_default=sa.text("'PLANNING'"), nullable=False
        ),
        sa.Column("invite_code", sa.String(length=32), nullable=False),
        sa.Column(
            "invite_expires_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now() + interval '14 days'"),
            nullable=False,
        ),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "budget_visibility IN ('PRIVATE', 'PUBLIC')", name=op.f("ck_trips_budget_visibility")
        ),
        sa.CheckConstraint(
            "status IN ('PLANNING', 'ACTIVE', 'COMPLETED', 'ARCHIVED')",
            name=op.f("ck_trips_status"),
        ),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name=op.f("ck_trips_date_order"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_trips_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trips")),
        sa.UniqueConstraint("invite_code", name=op.f("uq_trips_invite_code")),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("trip_id", sa.UUID(), nullable=False),
        sa.Column("actor_id", sa.UUID(), nullable=False),
        sa.Column("entity_type", sa.String(length=30), nullable=False),
        sa.Column("entity_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("old_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('CREATE', 'UPDATE', 'DELETE')", name=op.f("ck_audit_logs_action")
        ),
        sa.CheckConstraint(
            "entity_type IN ('EXPENSE', 'SETTLEMENT', 'ITEM', 'MEMBER', 'TRIP')",
            name=op.f("ck_audit_logs_entity_type"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_audit_logs_actor_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["trips.id"], name=op.f("fk_audit_logs_trip_id_trips"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index("ix_audit_logs_trip_id_id", "audit_logs", ["trip_id", "id"], unique=False)
    op.create_table(
        "trip_members",
        sa.Column("trip_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(length=20), server_default=sa.text("'EDITOR'"), nullable=False),
        sa.Column(
            "participation_status",
            sa.String(length=30),
            server_default=sa.text("'CONFIRMED'"),
            nullable=False,
        ),
        sa.Column("personal_budget_limit", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column(
            "penny_allocation_count", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "participation_status IN ('CONFIRMED', 'MAYBE', 'WITHDRAWN_OPEN_BALANCE', 'LEFT')",
            name=op.f("ck_trip_members_participation_status"),
        ),
        sa.CheckConstraint(
            "role IN ('ADMIN', 'EDITOR', 'VIEWER')", name=op.f("ck_trip_members_role")
        ),
        sa.CheckConstraint(
            "penny_allocation_count >= 0",
            name=op.f("ck_trip_members_penny_allocation_count_non_negative"),
        ),
        sa.CheckConstraint(
            "personal_budget_limit >= 0",
            name=op.f("ck_trip_members_personal_budget_limit_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"],
            ["trips.id"],
            name=op.f("fk_trip_members_trip_id_trips"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_trip_members_user_id_users")
        ),
        sa.PrimaryKeyConstraint("trip_id", "user_id", name=op.f("pk_trip_members")),
    )
    op.create_index("ix_trip_members_user_id", "trip_members", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_trip_members_user_id", table_name="trip_members")
    op.drop_table("trip_members")
    op.drop_index("ix_audit_logs_trip_id_id", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_table("trips")
