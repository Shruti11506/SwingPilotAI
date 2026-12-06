"""Provider-neutral market data types.

The provider layer converts whatever a vendor returns into these plain objects,
so every analytical module downstream is pure Python with no pandas, no network
and no vendor quirks. That is what makes the engines unit-testable.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import List, Optional


class DataUnavailable(Exception):
    """A series could not be retrieved. Never swallowed into fake values."""


class RateLimited(DataUnavailable):
    """The upstream provider refused because of request volume."""


@dataclass(frozen=True)
class Bar:
    """One OHLCV bar. Volume is None when the provider does not report it."""

    day: date
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None


@dataclass
class Series:
    """A symbol's bars plus the provenance needed to display them honestly."""

    symbol: str
    name: str
    bars: List[Bar]
    source: str
    fetched_at: datetime
    interval: str = "1d"
    #: True when the provider only supplies delayed or end-of-day values.
    delayed: bool = True

    @property
    def as_of(self) -> Optional[date]:
        """The date of the newest bar - what the UI must show, never 'now'."""
        return self.bars[-1].day if self.bars else None

    @property
    def closes(self) -> List[float]:
        return [b.close for b in self.bars]

    @property
    def latest(self) -> Optional[Bar]:
        return self.bars[-1] if self.bars else None

    @property
    def previous(self) -> Optional[Bar]:
        return self.bars[-2] if len(self.bars) > 1 else None

    def age_days(self, today: Optional[date] = None) -> Optional[int]:
        if not self.bars:
            return None
        return ((today or datetime.now(timezone.utc).date()) - self.bars[-1].day).days


@dataclass
class SeriesResult:
    """Either a series or the reason there is not one. Never both, never neither."""

    key: str
    series: Optional[Series] = None
    error: Optional[str] = None
    unavailable_reason: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.series is not None and bool(self.series.bars)


@dataclass
class ProviderStatus:
    """What happened on a fetch, surfaced to the API for the stale indicator."""

    source: str
    note: str
    requested: int = 0
    succeeded: int = 0
    failed_symbols: List[str] = field(default_factory=list)
    rate_limited: bool = False
    fetched_at: Optional[datetime] = None

    @property
    def coverage_pct(self) -> Optional[float]:
        if not self.requested:
            return None
        return round(100.0 * self.succeeded / self.requested, 1)
