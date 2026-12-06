"""ORM models for Phase 10 — AI Trading Journal & Self-Improvement Engine.

Tables
------
journal_entries     : one row per logged trade review
trade_tags          : reusable tags for entries
entry_tag_links     : many-to-many join
journal_insights    : AI-generated insights linked to entries
mistake_patterns    : account-wide recurring mistakes detected by analysis engine
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer,
    Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

MONEY = Numeric(18, 4)
PCT = Numeric(10, 6)


# ---------------------------------------------------------------------------
# Tags (lookup table reused across entries)
# ---------------------------------------------------------------------------

class TradeTag(Base):
    __tablename__ = "trade_tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    colour: Mapped[str] = mapped_column(String(16), nullable=False, default="#6B7280")

    __table_args__ = (
        UniqueConstraint("name", name="uq_trade_tags_name"),
    )


# ---------------------------------------------------------------------------
# Core journal entry
# ---------------------------------------------------------------------------

class JournalEntry(Base):
    """One trade review — may be linked to a live position or entered manually."""

    __tablename__ = "journal_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Optional link to a live trade position
    position_id: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True, index=True,
        comment="References trade_positions.id when reviewing a live trade",
    )

    # Trade basics (denormalised so journal is self-contained)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False, default="long")
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    exit_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    entry_price: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    exit_price: Mapped[Optional[float]] = mapped_column(Numeric(18, 4), nullable=True)
    shares: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    stop_loss: Mapped[Optional[float]] = mapped_column(Numeric(18, 4), nullable=True)
    take_profit: Mapped[Optional[float]] = mapped_column(Numeric(18, 4), nullable=True)

    # Outcome (computed on save when exit_price is known)
    pnl: Mapped[Optional[float]] = mapped_column(Numeric(18, 4), nullable=True)
    pnl_pct: Mapped[Optional[float]] = mapped_column(Numeric(10, 6), nullable=True)
    r_multiple: Mapped[Optional[float]] = mapped_column(Numeric(10, 4), nullable=True)
    outcome: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # win|loss|breakeven|open

    # Setup & process
    setup_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    timeframe: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    market_condition: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # Behavioural score (1-10) and plan adherence
    emotion_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    followed_plan: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    # Free-text review fields
    pre_trade_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    post_trade_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lessons_learned: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # AI summary (populated by analysis engine)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)   # 0-100 process quality score

    # Flexible extras
    extra: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False,
    )

    tags: Mapped[List["EntryTagLink"]] = relationship(
        back_populates="entry", cascade="all, delete-orphan",
    )
    insights: Mapped[List["JournalInsight"]] = relationship(
        back_populates="entry", cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_journal_entries_symbol", "symbol"),
        Index("ix_journal_entries_entry_date", "entry_date"),
        Index("ix_journal_entries_outcome", "outcome"),
        Index("ix_journal_entries_setup_type", "setup_type"),
    )


class EntryTagLink(Base):
    """Many-to-many between journal_entries and trade_tags."""

    __tablename__ = "entry_tag_links"

    entry_id: Mapped[int] = mapped_column(
        ForeignKey("journal_entries.id", ondelete="CASCADE"), primary_key=True,
    )
    tag_id: Mapped[int] = mapped_column(
        ForeignKey("trade_tags.id", ondelete="CASCADE"), primary_key=True,
    )

    entry: Mapped["JournalEntry"] = relationship(back_populates="tags")
    tag: Mapped["TradeTag"] = relationship()


# ---------------------------------------------------------------------------
# AI insights
# ---------------------------------------------------------------------------

class JournalInsight(Base):
    """One AI-generated insight linked to a journal entry."""

    __tablename__ = "journal_insights"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entry_id: Mapped[int] = mapped_column(
        ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False,
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )

    entry: Mapped["JournalEntry"] = relationship(back_populates="insights")

    __table_args__ = (
        Index("ix_journal_insights_entry_id", "entry_id"),
        Index("ix_journal_insights_category", "category"),
    )


# ---------------------------------------------------------------------------
# Mistake patterns (account-wide)
# ---------------------------------------------------------------------------

class MistakePattern(Base):
    """A recurring mistake detected across multiple journal entries."""

    __tablename__ = "mistake_patterns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    occurrences: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_pnl_impact: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False, default=0)
    entry_ids: Mapped[List[Any]] = mapped_column(JSONB, nullable=False, default=list)
    suggestion: Mapped[str] = mapped_column(Text, nullable=False, default="")
    last_seen: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False,
    )

    __table_args__ = (
        Index("ix_mistake_patterns_category", "category"),
        Index("ix_mistake_patterns_occurrences", "occurrences"),
    )
