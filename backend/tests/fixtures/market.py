"""Deterministic fixtures for the market engines.

These are synthetic series with known shapes, kept apart from any real market
data. Nothing here is ever served by the application.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence

from app.data.base import Bar, ProviderStatus, Series

START = date(2024, 1, 1)


def make_bars(
    closes: Sequence[float],
    start: date = START,
    spread: float = 0.01,
    volumes: Optional[Sequence[float]] = None,
    base_volume: float = 1_000_000.0,
) -> List[Bar]:
    return [
        Bar(
            day=start + timedelta(days=i),
            open=c,
            high=c * (1 + spread),
            low=c * (1 - spread),
            close=c,
            volume=(volumes[i] if volumes is not None else base_volume + i),
        )
        for i, c in enumerate(closes)
    ]


def surging_volumes(n: int, base: float = 1_000_000.0, multiple: float = 3.0) -> List[float]:
    """Flat volume with a surge on the final bar, for volume-expansion tests."""
    out = [base] * n
    if n:
        out[-1] = base * multiple
    return out


def make_series(
    symbol: str,
    closes: Sequence[float],
    name: Optional[str] = None,
    volumes: Optional[Sequence[float]] = None,
    spread: float = 0.01,
) -> Series:
    return Series(
        symbol=symbol,
        name=name or symbol,
        bars=make_bars(closes, spread=spread, volumes=volumes),
        source="fixture",
        fetched_at=datetime(2026, 11, 29, tzinfo=timezone.utc),
        delayed=True,
    )


def trending(n: int = 300, drift: float = 0.003, base: float = 100.0) -> List[float]:
    """Smooth compounding series; drift > 0 rises, < 0 falls."""
    return [base * ((1 + drift) ** i) for i in range(n)]


def wavy(n: int = 300, base: float = 100.0, amplitude: float = 5.0, period: int = 20) -> List[float]:
    """Oscillating series that produces real swing highs and lows."""
    import math

    return [base + amplitude * math.sin(2 * math.pi * i / period) for i in range(n)]


class FakeProvider:
    """A provider that serves fixtures and can simulate partial failure."""

    def __init__(self, series: Dict[str, Series], failed: Optional[List[str]] = None):
        self._series = series
        self._failed = failed or []
        self.calls = 0

    def fetch_many(self, symbols: Sequence[str], names=None, period=None):
        self.calls += 1
        out = {s: self._series[s] for s in symbols if s in self._series}
        status = ProviderStatus(
            source="fixture",
            note="Deterministic test data.",
            requested=len(symbols),
            succeeded=len(out),
            failed_symbols=[s for s in symbols if s not in out],
            fetched_at=datetime(2026, 11, 29, tzinfo=timezone.utc),
        )
        return out, status


class EmptyProvider:
    """Serves nothing, so every consumer must degrade honestly."""

    def fetch_many(self, symbols: Sequence[str], names=None, period=None):
        return {}, ProviderStatus(
            source="fixture",
            note="No data.",
            requested=len(symbols),
            succeeded=0,
            failed_symbols=list(symbols),
            fetched_at=datetime(2026, 11, 29, tzinfo=timezone.utc),
        )
