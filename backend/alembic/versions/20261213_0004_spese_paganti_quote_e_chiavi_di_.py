"""spese, paganti, quote e chiavi di idempotenza

Quarta migrazione della v0.1: spese reali con uno o più paganti e la divisione
delle quote (uguale, selettiva, percentuale, importi esatti). Una spesa può essere
collegata a una tappa come acconto o come pagamento completo. Le chiavi di
idempotenza evitano spese doppie su retry o doppio clic.
Le valute diverse dalla valuta base arriveranno con i tassi di cambio (v1.0).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13 19:34:50.291349

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "idempotency_keys",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("idempotency_key", sa.UUID(), nullable=False),
        sa.Column("endpoint", sa.String(length=100), nullable=False),
        sa.Column("request_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("response_status", sa.SmallInteger(), nullable=False),
        sa.Column("response_body", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now() + interval '7 days'"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_idempotency_keys_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "idempotency_key", name=op.f("pk_idempotency_keys")),
    )
    op.create_index(
        "ix_idempotency_keys_expires_at", "idempotency_keys", ["expires_at"], unique=False
    )
    op.create_table(
        "expenses",
        sa.Column("trip_id", sa.UUID(), nullable=False),
        sa.Column("linked_item_id", sa.UUID(), nullable=True),
        sa.Column("is_deposit", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("expense_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("amount_original", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency_original", sa.CHAR(length=3), nullable=False),
        sa.Column("exchange_rate_frozen", sa.Numeric(precision=14, scale=6), nullable=False),
        sa.Column("amount_base", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "is_bank_override", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("split_mode", sa.String(length=20), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('TRANSPORT', 'ACCOMMODATION', 'ACTIVITY', 'FOOD', 'OTHER')",
            name=op.f("ck_expenses_category"),
        ),
        sa.CheckConstraint(
            "split_mode IN ('EQUAL', 'SELECTIVE', 'PERCENTAGE', 'EXACT')",
            name=op.f("ck_expenses_split_mode"),
        ),
        sa.CheckConstraint("amount_base > 0", name=op.f("ck_expenses_amount_base_positive")),
        sa.CheckConstraint(
            "amount_original > 0", name=op.f("ck_expenses_amount_original_positive")
        ),
        sa.CheckConstraint(
            "exchange_rate_frozen > 0", name=op.f("ck_expenses_exchange_rate_positive")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_expenses_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["linked_item_id"],
            ["trip_items.id"],
            name=op.f("fk_expenses_linked_item_id_trip_items"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["trips.id"], name=op.f("fk_expenses_trip_id_trips"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_expenses")),
    )
    op.create_index(
        "ix_expenses_linked_item",
        "expenses",
        ["linked_item_id"],
        unique=False,
        postgresql_where=sa.text("linked_item_id IS NOT NULL AND deleted_at IS NULL"),
    )
    op.create_index(
        "ix_expenses_trip_active",
        "expenses",
        ["trip_id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "expense_payers",
        sa.Column("expense_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("amount_paid_base", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.CheckConstraint(
            "amount_paid_base > 0", name=op.f("ck_expense_payers_amount_paid_positive")
        ),
        sa.ForeignKeyConstraint(
            ["expense_id"],
            ["expenses.id"],
            name=op.f("fk_expense_payers_expense_id_expenses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_expense_payers_user_id_users")
        ),
        sa.PrimaryKeyConstraint("expense_id", "user_id", name=op.f("pk_expense_payers")),
    )
    op.create_table(
        "expense_splits",
        sa.Column("expense_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("amount_owed_base", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("share_value", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.CheckConstraint(
            "amount_owed_base >= 0", name=op.f("ck_expense_splits_amount_owed_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["expense_id"],
            ["expenses.id"],
            name=op.f("fk_expense_splits_expense_id_expenses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_expense_splits_user_id_users")
        ),
        sa.PrimaryKeyConstraint("expense_id", "user_id", name=op.f("pk_expense_splits")),
    )


def downgrade() -> None:
    op.drop_table("expense_splits")
    op.drop_table("expense_payers")
    op.drop_index(
        "ix_expenses_trip_active",
        table_name="expenses",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_index(
        "ix_expenses_linked_item",
        table_name="expenses",
        postgresql_where=sa.text("linked_item_id IS NOT NULL AND deleted_at IS NULL"),
    )
    op.drop_table("expenses")
    op.drop_index("ix_idempotency_keys_expires_at", table_name="idempotency_keys")
    op.drop_table("idempotency_keys")
