"""Phase 11 — Agent conversations and monitoring tasks.

Revision: 0008_agent
Down: 0007_journal
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008_agent"
down_revision = "0007_journal"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Persistent conversation threads
    op.create_table(
        "agent_conversations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  onupdate=sa.func.now(), nullable=False),
        sa.Column("meta", JSONB, nullable=True),
    )

    # Messages within a conversation
    op.create_table(
        "agent_messages",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("conversation_id", sa.Integer,
                  sa.ForeignKey("agent_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.Text, nullable=False),          # user | assistant | system
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("intent", sa.Text, nullable=True),         # classified intent
        sa.Column("tool_calls", JSONB, nullable=True),       # list of executed tasks
        sa.Column("context_snapshot", JSONB, nullable=True), # key resolved entities at time of message
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_agent_messages_conversation_id", "agent_messages", ["conversation_id"])

    # Monitoring tasks (persistent, survive server restarts)
    op.create_table(
        "agent_monitoring_tasks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("symbol", sa.Text, nullable=False),
        sa.Column("condition_type", sa.Text, nullable=False),  # support_break, resistance_breakout, etc.
        sa.Column("condition_params", JSONB, nullable=False),
        sa.Column("status", sa.Text, nullable=False, server_default="active"),  # active | triggered | cancelled
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trigger_detail", JSONB, nullable=True),
        sa.Column("note", sa.Text, nullable=True),
    )
    op.create_index("ix_agent_monitoring_tasks_symbol", "agent_monitoring_tasks", ["symbol"])
    op.create_index("ix_agent_monitoring_tasks_status", "agent_monitoring_tasks", ["status"])


def downgrade() -> None:
    op.drop_table("agent_monitoring_tasks")
    op.drop_index("ix_agent_messages_conversation_id", "agent_messages")
    op.drop_table("agent_messages")
    op.drop_table("agent_conversations")
