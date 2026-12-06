"""Portfolio, ledger, positions, entries, exits, events, stop/target history, journal, snapshots

Revision ID: 0005_portfolio
Revises: 0004_risk
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_portfolio"
down_revision: Union[str, None] = "0004_risk"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MONEY = sa.Numeric(18, 4)
PX = sa.Numeric(18, 4)


def upgrade() -> None:
    op.create_table(
        "portfolios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("base_currency", sa.String(length=8), nullable=False, server_default="INR"),
        sa.Column("initial_capital", MONEY, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_portfolios"),
        sa.UniqueConstraint("name", name="uq_portfolios_name"),
    )
    op.create_index("ix_portfolios_active", "portfolios", ["is_active"])

    op.create_table(
        "trade_positions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("portfolio_id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False, server_default="NSE"),
        sa.Column("name", sa.String(length=128), nullable=True),
        sa.Column("sector", sa.String(length=64), nullable=True),
        sa.Column("direction", sa.String(length=8), nullable=False, server_default="long"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="OPEN"),
        sa.Column("original_stop", PX, nullable=True),
        sa.Column("stop_loss", PX, nullable=True),
        sa.Column("original_target1", PX, nullable=True),
        sa.Column("original_target2", PX, nullable=True),
        sa.Column("target1", PX, nullable=True),
        sa.Column("target2", PX, nullable=True),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="manual"),
        sa.Column("plan_ref", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("thesis", sa.Text(), nullable=False, server_default=""),
        sa.Column("entry_rationale", sa.Text(), nullable=False, server_default=""),
        sa.Column("setup_type", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_trade_positions"),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], name="fk_trade_positions_portfolio_id_portfolios"),
    )
    op.create_index("ix_trade_positions_portfolio_id", "trade_positions", ["portfolio_id"])
    op.create_index("ix_trade_positions_status", "trade_positions", ["status"])
    op.create_index("ix_trade_positions_symbol", "trade_positions", ["symbol"])

    op.create_table(
        "portfolio_ledger",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("portfolio_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("amount", MONEY, nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=True),
        sa.Column("symbol", sa.String(length=32), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_portfolio_ledger"),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], name="fk_portfolio_ledger_portfolio_id_portfolios"),
        sa.ForeignKeyConstraint(["position_id"], ["trade_positions.id"], name="fk_portfolio_ledger_position_id_trade_positions"),
        sa.UniqueConstraint("portfolio_id", "idempotency_key", name="uq_portfolio_ledger_idem"),
    )
    op.create_index("ix_portfolio_ledger_portfolio_id", "portfolio_ledger", ["portfolio_id"])
    op.create_index("ix_portfolio_ledger_position_id", "portfolio_ledger", ["position_id"])
    op.create_index("ix_portfolio_ledger_at", "portfolio_ledger", ["at"])

    op.create_table(
        "trade_entries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("price", PX, nullable=False),
        sa.Column("charges", MONEY, nullable=False, server_default="0"),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id", name="pk_trade_entries"),
        sa.ForeignKeyConstraint(["position_id"], ["trade_positions.id"], name="fk_trade_entries_position_id_trade_positions"),
        sa.UniqueConstraint("position_id", "idempotency_key", name="uq_trade_entries_idem"),
    )
    op.create_index("ix_trade_entries_position_id", "trade_entries", ["position_id"])

    op.create_table(
        "trade_exits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("price", PX, nullable=False),
        sa.Column("charges", MONEY, nullable=False, server_default="0"),
        sa.Column("reason", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id", name="pk_trade_exits"),
        sa.ForeignKeyConstraint(["position_id"], ["trade_positions.id"], name="fk_trade_exits_position_id_trade_positions"),
        sa.UniqueConstraint("position_id", "idempotency_key", name="uq_trade_exits_idem"),
    )
    op.create_index("ix_trade_exits_position_id", "trade_exits", ["position_id"])

    op.create_table(
        "trade_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("previous", sa.String(length=24), nullable=False),
        sa.Column("new", sa.String(length=24), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("related_transaction", sa.String(length=128), nullable=True),
        sa.Column("price", PX, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_trade_events"),
        sa.ForeignKeyConstraint(["position_id"], ["trade_positions.id"], name="fk_trade_events_position_id_trade_positions"),
    )
    op.create_index("ix_trade_events_position_id", "trade_events", ["position_id"])

    op.create_table(
        "stop_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("previous_level", PX, nullable=True),
        sa.Column("new_level", PX, nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="user"),
        sa.PrimaryKeyConstraint("id", name="pk_stop_history"),
        sa.ForeignKeyConstraint(["position_id"], ["trade_positions.id"], name="fk_stop_history_position_id_trade_positions"),
    )
    op.create_index("ix_stop_history_position_id", "stop_history", ["position_id"])

    op.create_table(
        "target_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=16), nullable=False, server_default="target1"),
        sa.Column("previous_level", PX, nullable=True),
        sa.Column("new_level", PX, nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="user"),
        sa.PrimaryKeyConstraint("id", name="pk_target_history"),
        sa.ForeignKeyConstraint(["position_id"], ["trade_positions.id"], name="fk_target_history_position_id_trade_positions"),
    )
    op.create_index("ix_target_history_position_id", "target_history", ["position_id"])

    op.create_table(
        "trade_journal",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("thesis", sa.Text(), nullable=False, server_default=""),
        sa.Column("entry_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("exit_rationale", sa.Text(), nullable=False, server_default=""),
        sa.Column("strategy", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("setup_type", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("market_conditions", sa.Text(), nullable=False, server_default=""),
        sa.Column("mistakes", sa.Text(), nullable=False, server_default=""),
        sa.Column("lessons", sa.Text(), nullable=False, server_default=""),
        sa.Column("emotional_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_trade_journal"),
        sa.ForeignKeyConstraint(["position_id"], ["trade_positions.id"], name="fk_trade_journal_position_id_trade_positions"),
        sa.UniqueConstraint("position_id", name="uq_trade_journal_position_id"),
    )
    op.create_index("ix_trade_journal_position_id", "trade_journal", ["position_id"])

    op.create_table(
        "portfolio_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("portfolio_id", sa.Integer(), nullable=False),
        sa.Column("at", sa.Date(), nullable=False),
        sa.Column("equity", MONEY, nullable=False),
        sa.Column("cash", MONEY, nullable=False),
        sa.Column("invested", MONEY, nullable=False),
        sa.Column("realized_pnl", MONEY, nullable=False, server_default="0"),
        sa.Column("unrealized_pnl", MONEY, nullable=True),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_portfolio_snapshots"),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], name="fk_portfolio_snapshots_portfolio_id_portfolios"),
        sa.UniqueConstraint("portfolio_id", "at", name="uq_portfolio_snapshots_at"),
    )
    op.create_index("ix_portfolio_snapshots_portfolio_id", "portfolio_snapshots", ["portfolio_id"])


def downgrade() -> None:
    for ix, tbl in [
        ("ix_portfolio_snapshots_portfolio_id", "portfolio_snapshots"),
        ("ix_trade_journal_position_id", "trade_journal"),
        ("ix_target_history_position_id", "target_history"),
        ("ix_stop_history_position_id", "stop_history"),
        ("ix_trade_events_position_id", "trade_events"),
        ("ix_trade_exits_position_id", "trade_exits"),
        ("ix_trade_entries_position_id", "trade_entries"),
        ("ix_portfolio_ledger_at", "portfolio_ledger"),
        ("ix_portfolio_ledger_position_id", "portfolio_ledger"),
        ("ix_portfolio_ledger_portfolio_id", "portfolio_ledger"),
    ]:
        op.drop_index(ix, table_name=tbl)
    op.drop_table("portfolio_snapshots")
    op.drop_table("trade_journal")
    op.drop_table("target_history")
    op.drop_table("stop_history")
    op.drop_table("trade_events")
    op.drop_table("trade_exits")
    op.drop_table("trade_entries")
    op.drop_table("portfolio_ledger")
    for ix in ("ix_trade_positions_symbol", "ix_trade_positions_status", "ix_trade_positions_portfolio_id"):
        op.drop_index(ix, table_name="trade_positions")
    op.drop_table("trade_positions")
    op.drop_index("ix_portfolios_active", table_name="portfolios")
    op.drop_table("portfolios")
