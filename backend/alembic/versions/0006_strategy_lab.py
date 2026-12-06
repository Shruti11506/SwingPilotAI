"""Strategy Lab & Backtesting Engine — Phase 9

Revision ID: 0006_strategy_lab
Revises: 0005_portfolio
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_strategy_lab"
down_revision: Union[str, None] = "0005_portfolio"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MONEY = sa.Numeric(18, 4)
PCT = sa.Numeric(10, 6)


def upgrade() -> None:
    # ------------------------------------------------------------------ #
    # strategies — user-defined trading strategies                        #
    # ------------------------------------------------------------------ #
    op.create_table(
        "strategies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("template_key", sa.String(64), nullable=True),   # e.g. "ema_crossover"
        sa.Column("direction", sa.String(8), nullable=False, server_default="long"),  # long|short|both
        sa.Column("entry_logic", sa.String(8), nullable=False, server_default="AND"),  # AND|OR
        sa.Column("exit_logic", sa.String(8), nullable=False, server_default="AND"),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_strategies_is_active", "strategies", ["is_active"])
    op.create_index("ix_strategies_template_key", "strategies", ["template_key"])
    op.create_unique_constraint("uq_strategies_name", "strategies", ["name"])

    # ------------------------------------------------------------------ #
    # strategy_rules — individual entry/exit/filter conditions            #
    # ------------------------------------------------------------------ #
    op.create_table(
        "strategy_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rule_type", sa.String(16), nullable=False),   # entry|exit|filter
        sa.Column("seq", sa.Integer(), nullable=False, server_default="0"),
        # Condition: left_indicator OP right_indicator_or_value
        sa.Column("left_indicator", sa.String(64), nullable=False),
        sa.Column("left_params", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("operator", sa.String(16), nullable=False),    # >, <, >=, <=, ==, crosses_above, crosses_below, is_true
        sa.Column("right_type", sa.String(16), nullable=False, server_default="value"),  # value|indicator
        sa.Column("right_value", sa.Numeric(20, 6), nullable=True),
        sa.Column("right_indicator", sa.String(64), nullable=True),
        sa.Column("right_params", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("label", sa.String(128), nullable=False, server_default=""),
    )
    op.create_index("ix_strategy_rules_strategy_id", "strategy_rules", ["strategy_id"])

    # ------------------------------------------------------------------ #
    # backtest_runs — one complete backtest execution                     #
    # ------------------------------------------------------------------ #
    op.create_table(
        "backtest_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("strategy_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        # Configuration
        sa.Column("symbols", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("initial_capital", MONEY, nullable=False),
        sa.Column("commission_pct", PCT, nullable=False, server_default="0.001"),
        sa.Column("slippage_pct", PCT, nullable=False, server_default="0.001"),
        sa.Column("benchmark_symbol", sa.String(32), nullable=True),
        sa.Column("position_sizing", sa.String(32), nullable=False, server_default="fixed_pct"),  # fixed_pct|risk_pct|fixed_shares
        sa.Column("position_size_pct", PCT, nullable=True),
        sa.Column("max_open_positions", sa.Integer(), nullable=False, server_default="10"),
        # Execution
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),  # pending|running|completed|failed
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        # Results (populated on completion)
        sa.Column("metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("risk_metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("benchmark_metrics", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("total_trades", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("experiment_id", sa.Integer(), nullable=True),  # FK added after experiment table
    )
    op.create_index("ix_backtest_runs_strategy_id", "backtest_runs", ["strategy_id"])
    op.create_index("ix_backtest_runs_status", "backtest_runs", ["status"])
    op.create_index("ix_backtest_runs_created_at", "backtest_runs", ["created_at"])

    # ------------------------------------------------------------------ #
    # backtest_trades — per-trade record for each completed simulation    #
    # ------------------------------------------------------------------ #
    op.create_table(
        "backtest_trades",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("symbol", sa.String(32), nullable=False),
        sa.Column("direction", sa.String(8), nullable=False, server_default="long"),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("entry_price", MONEY, nullable=False),
        sa.Column("exit_date", sa.Date(), nullable=True),
        sa.Column("exit_price", MONEY, nullable=True),
        sa.Column("exit_reason", sa.String(32), nullable=True),  # signal|stop|target|end_of_period
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("gross_pnl", MONEY, nullable=True),
        sa.Column("commission", MONEY, nullable=False, server_default="0"),
        sa.Column("slippage", MONEY, nullable=False, server_default="0"),
        sa.Column("net_pnl", MONEY, nullable=True),
        sa.Column("return_pct", PCT, nullable=True),
        sa.Column("hold_days", sa.Integer(), nullable=True),
        sa.Column("mae", PCT, nullable=True),   # maximum adverse excursion (%)
        sa.Column("mfe", PCT, nullable=True),   # maximum favourable excursion (%)
        sa.Column("entry_rule_matched", sa.Text(), nullable=True),
        sa.Column("exit_rule_matched", sa.Text(), nullable=True),
    )
    op.create_index("ix_backtest_trades_run_id", "backtest_trades", ["run_id"])
    op.create_index("ix_backtest_trades_symbol", "backtest_trades", ["symbol"])
    op.create_index("ix_backtest_trades_entry_date", "backtest_trades", ["entry_date"])

    # ------------------------------------------------------------------ #
    # backtest_equity_curve — daily equity snapshots per run              #
    # ------------------------------------------------------------------ #
    op.create_table(
        "backtest_equity_curve",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("equity", MONEY, nullable=False),
        sa.Column("cash", MONEY, nullable=False),
        sa.Column("invested", MONEY, nullable=False, server_default="0"),
        sa.Column("open_positions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("benchmark_equity", MONEY, nullable=True),
    )
    op.create_index("ix_backtest_equity_run_id", "backtest_equity_curve", ["run_id"])
    op.create_unique_constraint("uq_backtest_equity_run_date", "backtest_equity_curve", ["run_id", "date"])

    # ------------------------------------------------------------------ #
    # strategy_experiments — named experiment groups for comparison       #
    # ------------------------------------------------------------------ #
    op.create_table(
        "strategy_experiments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_unique_constraint("uq_strategy_experiments_name", "strategy_experiments", ["name"])

    # Add FK from backtest_runs -> strategy_experiments now that the table exists
    op.create_foreign_key(
        "fk_backtest_runs_experiment_id",
        "backtest_runs", "strategy_experiments",
        ["experiment_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_backtest_runs_experiment_id", "backtest_runs", ["experiment_id"])


def downgrade() -> None:
    op.drop_constraint("fk_backtest_runs_experiment_id", "backtest_runs", type_="foreignkey")
    op.drop_index("ix_backtest_runs_experiment_id", table_name="backtest_runs")
    op.drop_table("strategy_experiments")
    op.drop_table("backtest_equity_curve")
    op.drop_table("backtest_trades")
    op.drop_index("ix_backtest_runs_created_at", table_name="backtest_runs")
    op.drop_index("ix_backtest_runs_status", table_name="backtest_runs")
    op.drop_index("ix_backtest_runs_strategy_id", table_name="backtest_runs")
    op.drop_table("backtest_runs")
    op.drop_index("ix_strategy_rules_strategy_id", table_name="strategy_rules")
    op.drop_table("strategy_rules")
    op.drop_constraint("uq_strategies_name", "strategies", type_="unique")
    op.drop_index("ix_strategies_template_key", table_name="strategies")
    op.drop_index("ix_strategies_is_active", table_name="strategies")
    op.drop_table("strategies")
