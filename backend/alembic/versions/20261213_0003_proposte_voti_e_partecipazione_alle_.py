"""proposte, voti e partecipazione alle tappe

Terza migrazione della v0.1: lavagna proposte e itinerario nella stessa tabella
(trip_items), un voto modificabile per utente e scheda, rinunce alle singole tappe.
Commenti (v1.0) e documenti (v1.5) arriveranno con migrazioni dedicate.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13 18:52:36.872111

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trip_items",
        sa.Column("trip_id", sa.UUID(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column(
            "status", sa.String(length=30), server_default=sa.text("'PROPOSAL'"), nullable=False
        ),
        sa.Column(
            "pricing_mode",
            sa.String(length=20),
            server_default=sa.text("'TOTAL_SHARED'"),
            nullable=False,
        ),
        sa.Column(
            "estimated_cost_original",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("original_currency", sa.CHAR(length=3), nullable=False),
        sa.Column("external_url", sa.Text(), nullable=True),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("location_name", sa.String(length=200), nullable=True),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("is_multi_day", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("start_datetime", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_datetime", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('TRANSPORT', 'ACCOMMODATION', 'ACTIVITY', 'FOOD', 'OTHER')",
            name=op.f("ck_trip_items_category"),
        ),
        sa.CheckConstraint(
            "pricing_mode IN ('TOTAL_SHARED', 'FIXED_PER_PERSON')",
            name=op.f("ck_trip_items_pricing_mode"),
        ),
        sa.CheckConstraint(
            "status IN ('PROPOSAL', 'CONFIRMED', 'NEEDS_RESCHEDULE')",
            name=op.f("ck_trip_items_status"),
        ),
        sa.CheckConstraint(
            "end_datetime IS NULL OR start_datetime IS NULL OR end_datetime >= start_datetime",
            name=op.f("ck_trip_items_datetime_order"),
        ),
        sa.CheckConstraint(
            "estimated_cost_original >= 0", name=op.f("ck_trip_items_estimated_cost_non_negative")
        ),
        sa.CheckConstraint(
            "latitude BETWEEN -90 AND 90", name=op.f("ck_trip_items_latitude_range")
        ),
        sa.CheckConstraint(
            "longitude BETWEEN -180 AND 180", name=op.f("ck_trip_items_longitude_range")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_trip_items_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["trips.id"], name=op.f("fk_trip_items_trip_id_trips"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trip_items")),
    )
    op.create_index(
        "ix_trip_items_trip_id_status", "trip_items", ["trip_id", "status"], unique=False
    )
    op.create_table(
        "item_participants",
        sa.Column("item_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("is_participating", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["trip_items.id"],
            name=op.f("fk_item_participants_item_id_trip_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_item_participants_user_id_users")
        ),
        sa.PrimaryKeyConstraint("item_id", "user_id", name=op.f("pk_item_participants")),
    )
    op.create_table(
        "item_votes",
        sa.Column("item_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("vote", sa.String(length=20), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "vote IN ('APPROVE', 'NEUTRAL', 'OPPOSE')", name=op.f("ck_item_votes_vote")
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["trip_items.id"],
            name=op.f("fk_item_votes_item_id_trip_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_item_votes_user_id_users")
        ),
        sa.PrimaryKeyConstraint("item_id", "user_id", name=op.f("pk_item_votes")),
    )


def downgrade() -> None:
    op.drop_table("item_votes")
    op.drop_table("item_participants")
    op.drop_index("ix_trip_items_trip_id_status", table_name="trip_items")
    op.drop_table("trip_items")
