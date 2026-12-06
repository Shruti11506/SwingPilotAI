"""AI Trading Journal & Self-Improvement Engine — Phase 10

Revision ID: 0007_journal
Revises: 0006_strategy_lab
Create Date: 2026-12-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_journal"
down_revision: Union[str, None] = "0006_strategy_lab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MONEY = sa.Numeric(18, 4)
PCT = sa.Numeric(10, 6)


def upgrade() -> None:
    # ------------------------------------------------------------------ tags
    op.create_table(
        "trade_tags",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("colour", sa.String(16), nullable=False, server_default="#6B7280"),
        sa.UniqueConstraint("name", name="uq_trade_tags_name"),
    )

    # -------------------------------------------------------- journal_entries
    op.create_table(
        "journal_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("position_id", sa.Integer(), nullable=True),
        sa.Column("symbol", sa.String(16), nullable=False),
        sa.Column("direction", sa.String(8), nullable=False, server_default="long"),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("exit_date", sa.Date(), nullable=True),
        sa.Column("entry_price", MONEY, nullable=False),
        sa.Column("exit_price", MONEY, nullable=True),
        sa.Column("shares", MONEY, nullable=False),
        sa.Column("stop_loss", MONEY, nullable=True),
        sa.Column("take_profit", MONEY, nullable=True),
        sa.Column("pnl", MONEY, nullable=True),
        sa.Column("pnl_pct", PCT, nullable=True),
        sa.Column("r_multiple", sa.Numeric(10, 4), nullable=True),
        sa.Column("outcome", sa.String(16), nullable=True),
        sa.Column("setup_type", sa.String(64), nullable=True),
        sa.Column("timeframe", sa.String(16), nullable=True),
        sa.Column("market_condition", sa.String(32), nullable=True),
        sa.Column("emotion_score", sa.Integer(), nullable=True),
        sa.Column("followed_plan", sa.Boolean(), nullable=True),
        sa.Column("pre_trade_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("post_trade_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("lessons_learned", sa.Text(), nullable=False, server_default=""),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("ai_score", sa.Integer(), nullable=True),
        sa.Column("extra", postgresql.JSONB(), nullable=False, server_default="{}"),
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
    )
    op.create_index("ix_journal_entries_symbol", "journal_entries", ["symbol"])
    op.create_index("ix_journal_entries_entry_date", "journal_entries", ["entry_date"])
    op.create_index("ix_journal_entries_outcome", "journal_entries", ["outcome"])
    op.create_index("ix_journal_entries_setup_type", "journal_entries", ["setup_type"])
    op.create_index("ix_journal_entries_position_id", "journal_entries", ["position_id"])

    # ------------------------------------------------------- entry_tag_links
    op.create_table(
        "entry_tag_links",
        sa.Column(
            "entry_id",
            sa.Integer(),
            sa.ForeignKey("journal_entries.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "tag_id",
            sa.Integer(),
            sa.ForeignKey("trade_tags.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    # ----------------------------------------------------- journal_insights
    op.create_table(
        "journal_insights",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "entry_id",
            sa.Integer(),
            sa.ForeignKey("journal_entries.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        sa.Column("title", sa.String(128), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_journal_insights_entry_id", "journal_insights", ["entry_id"])
    op.create_index("ix_journal_insights_category", "journal_insights", ["category"])

    # --------------------------------------------------- mistake_patterns
    op.create_table(
        "mistake_patterns",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("occurrences", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("total_pnl_impact", MONEY, nullable=False, server_default="0"),
        sa.Column("entry_ids", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("suggestion", sa.Text(), nullable=False, server_default=""),
        sa.Column("last_seen", sa.Date(), nullable=True),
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
    )
    op.create_index("ix_mistake_patterns_category", "mistake_patterns", ["category"])
    op.create_index("ix_mistake_patterns_occurrences", "mistake_patterns", ["occurrences"])


def downgrade() -> None:
    op.drop_table("mistake_patterns")
    op.drop_table("journal_insights")
    op.drop_table("entry_tag_links")
    op.drop_table("journal_entries")
    op.drop_table("trade_tags")
