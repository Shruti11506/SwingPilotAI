"""Risk profiles, positions, closed trades, equity snapshots, assessments

Revision ID: 0004_risk
Revises: 0003_scanner
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_risk"
down_revision: Union[str, None] = "0003_scanner"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "risk_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("preset", sa.String(length=32), nullable=False, server_default="moderate"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_risk_profiles"),
        sa.UniqueConstraint("name", name="uq_risk_profiles_name"),
    )
    op.create_index("ix_risk_profiles_active", "risk_profiles", ["is_active"])

    op.create_table(
        "portfolio_positions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("stop_loss", sa.Float(), nullable=True),
        sa.Column("target1", sa.Float(), nullable=True),
        sa.Column("target2", sa.Float(), nullable=True),
        sa.Column("current_price", sa.Float(), nullable=True),
        sa.Column("sector", sa.String(length=64), nullable=True),
        sa.Column("direction", sa.String(length=8), nullable=False, server_default="long"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("opened_at", sa.Date(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_portfolio_positions"),
    )
    op.create_index("ix_portfolio_positions_status", "portfolio_positions", ["status"])

    op.create_table(
        "closed_trades",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("realized_pnl", sa.Float(), nullable=False),
        sa.Column("sector", sa.String(length=64), nullable=True),
        sa.Column("closed_at", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_closed_trades"),
    )
    op.create_index("ix_closed_trades_closed_at", "closed_trades", ["closed_at"])

    op.create_table(
        "equity_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("at", sa.Date(), nullable=False),
        sa.Column("equity", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_equity_snapshots"),
        sa.UniqueConstraint("at", name="uq_equity_snapshots_at"),
    )
    op.create_index("ix_equity_snapshots_at", "equity_snapshots", ["at"])

    op.create_table(
        "risk_assessments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("verdict", sa.String(length=32), nullable=False),
        sa.Column("approved_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("planned_risk", sa.Float(), nullable=True),
        sa.Column("limiting_constraint", sa.String(length=32), nullable=True),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_risk_assessments"),
    )
    op.create_index("ix_risk_assessments_symbol", "risk_assessments", ["symbol"])


def downgrade() -> None:
    op.drop_index("ix_risk_assessments_symbol", table_name="risk_assessments")
    op.drop_table("risk_assessments")
    op.drop_index("ix_equity_snapshots_at", table_name="equity_snapshots")
    op.drop_table("equity_snapshots")
    op.drop_index("ix_closed_trades_closed_at", table_name="closed_trades")
    op.drop_table("closed_trades")
    op.drop_index("ix_portfolio_positions_status", table_name="portfolio_positions")
    op.drop_table("portfolio_positions")
    op.drop_index("ix_risk_profiles_active", table_name="risk_profiles")
    op.drop_table("risk_profiles")
