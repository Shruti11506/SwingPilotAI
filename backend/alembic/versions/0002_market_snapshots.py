"""Market intelligence snapshots

Revision ID: 0002_market
Revises: 0001_foundation
Create Date: 2026-11-29
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_market"
down_revision: Union[str, None] = "0001_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "market_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column(
            "captured_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("regime", sa.String(length=32), nullable=False),
        sa.Column("regime_score", sa.Float(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("posture", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("data_state", sa.String(length=16), nullable=False, server_default="ok"),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_market_snapshots"),
    )
    op.create_index("ix_market_snapshots_as_of", "market_snapshots", ["as_of"])
    op.create_index("ix_market_snapshots_captured_at", "market_snapshots", ["captured_at"])


def downgrade() -> None:
    op.drop_index("ix_market_snapshots_captured_at", table_name="market_snapshots")
    op.drop_index("ix_market_snapshots_as_of", table_name="market_snapshots")
    op.drop_table("market_snapshots")
