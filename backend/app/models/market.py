"""Persistence for market intelligence.

One row per captured snapshot. Later phases (journal, backtesting) need to know
what the regime actually read on a given date, so snapshots are kept rather than
recomputed from history that may have been revised.
"""

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import Date, DateTime, Float, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MarketSnapshot(Base):
    """A regime reading, with the payload that produced it."""

    __tablename__ = "market_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    #: Trading session the data reflects - NOT the time it was captured.
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    regime: Mapped[str] = mapped_column(String(32), nullable=False)
    regime_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    posture: Mapped[str] = mapped_column(String(32), nullable=False)

    source: Mapped[str] = mapped_column(String(64), nullable=False)
    data_state: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")

    #: The full overview payload, so a past reading can be inspected in full.
    payload: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_market_snapshots_as_of", "as_of"),
        Index("ix_market_snapshots_captured_at", "captured_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<MarketSnapshot {self.as_of} {self.regime}>"
