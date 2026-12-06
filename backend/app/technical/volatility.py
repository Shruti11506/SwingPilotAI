"""Volatility for a single stock (section 11).

Reuses the Phase 2 volatility analyser rather than duplicating it, and adds the
per-stock measures Phase 4 needs: average daily range, range expansion or
contraction, and a baseline percentile for this stock's own history.

Volatility is not direction. A high-volatility stock may be bullish or bearish.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.analysis.indicators import atr, atr_series, gap_pct, historical_volatility
from app.analysis.volatility import analyse_volatility as phase2_volatility
from app.data.base import Bar

#: Percentile bands against the stock's own one-year ATR history. Configurable.
BANDS = [
    (0.0, "low", "Low"),
    (25.0, "normal", "Normal"),
    (50.0, "elevated", "Elevated"),
    (75.0, "high", "High"),
    (90.0, "extreme", "Extreme"),
]


@dataclass
class VolatilityResult:
    classification: str = "unavailable"
    label: str = "Unavailable"
    atr14: Optional[float] = None
    atr_pct: Optional[float] = None
    percentile: Optional[float] = None
    historical_vol_pct: Optional[float] = None
    average_daily_range_pct: Optional[float] = None
    range_state: Optional[str] = None
    gap_pct: Optional[float] = None
    recent_gaps: int = 0
    baseline_atr_pct: Optional[float] = None
    implication: str = ""
    thresholds: Dict[str, float] = field(default_factory=lambda: {b[1]: b[0] for b in BANDS})
    evidence: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


def analyse_stock_volatility(bars: Sequence[Bar]) -> VolatilityResult:
    result = VolatilityResult()
    if len(bars) < 20:
        result.unavailable.append(f"Volatility needs about 20 candles; {len(bars)} available.")
        return result

    base = phase2_volatility(bars)
    result.classification = base.classification
    result.label = base.label
    result.atr_pct = base.atr_pct
    result.percentile = base.percentile
    result.historical_vol_pct = base.historical_vol_pct
    result.implication = base.implication
    result.evidence.extend(base.evidence)
    result.unavailable.extend(
        note for note in base.unavailable if "VIX" not in note  # VIX is an index measure
    )

    result.atr14 = round(atr(bars, 14), 4) if atr(bars, 14) is not None else None

    ranges = [
        (b.high - b.low) / b.close * 100.0
        for b in bars[-20:]
        if b.close
    ]
    if ranges:
        result.average_daily_range_pct = round(sum(ranges) / len(ranges), 3)
        result.evidence.append(
            f"Average daily range over 20 candles is {result.average_daily_range_pct:.2f}% of price."
        )

    series = [v for v in atr_series(bars, 14) if v is not None]
    if len(series) >= 40:
        recent = sum(series[-10:]) / 10
        baseline = sum(series[-40:-10]) / 30
        result.baseline_atr_pct = round(baseline / bars[-1].close * 100.0, 3) if bars[-1].close else None
        if baseline:
            ratio = recent / baseline
            if ratio >= 1.25:
                result.range_state = "expanding"
            elif ratio <= 0.8:
                result.range_state = "contracting"
            else:
                result.range_state = "steady"
            result.evidence.append(
                f"ATR over the last 10 candles is {ratio:.2f}x its prior 30-candle baseline: "
                f"range is {result.range_state}."
            )
    else:
        result.unavailable.append("Range expansion needs about 55 candles of ATR history.")

    if len(bars) > 1:
        gap = gap_pct(bars[-1], bars[-2])
        result.gap_pct = round(gap, 2) if gap is not None else None
    result.recent_gaps = sum(
        1
        for a, b in zip(bars[-21:-1], bars[-20:])
        if a.close and abs((b.open - a.close) / a.close) > 0.02
    )
    if result.recent_gaps:
        result.evidence.append(
            f"{result.recent_gaps} gap(s) over 2% in the last 20 candles."
        )

    if result.historical_vol_pct is None:
        hv = historical_volatility([b.close for b in bars], 20)
        result.historical_vol_pct = round(hv, 2) if hv is not None else None

    result.evidence.append(
        "Volatility measures how far price travels, not which way. A high-volatility "
        "stock may be bullish or bearish."
    )
    return result
