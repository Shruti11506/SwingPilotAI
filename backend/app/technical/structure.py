"""Price and market structure (section 9).

Swing points come from a configurable fractal pivot rule: a bar whose high
exceeds the `window` bars either side is a swing high, and the mirror for lows.
Nothing is labelled without that definition being satisfied, and every
classification says whether it is confirmed or tentative.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Sequence

from app.analysis.indicators import atr, bandwidth_series
from app.data.base import Bar

DEFAULT_WINDOW = 5
#: A structure read from fewer than this many swing points is tentative.
CONFIRMED_MIN_POINTS = 4


@dataclass
class SwingPoint:
    index: int
    day: date
    price: float
    kind: str   # "high" | "low"


@dataclass
class StructureResult:
    classification: str = "unknown"
    label: str = "Unknown"
    confirmed: bool = False
    swing_highs: List[SwingPoint] = field(default_factory=list)
    swing_lows: List[SwingPoint] = field(default_factory=list)
    higher_highs: Optional[bool] = None
    higher_lows: Optional[bool] = None
    lower_highs: Optional[bool] = None
    lower_lows: Optional[bool] = None
    compression: Optional[bool] = None
    range_high: Optional[float] = None
    range_low: Optional[float] = None
    recent_breakout: bool = False
    recent_breakdown: bool = False
    pullback_pct: Optional[float] = None
    structure_shift: Optional[str] = None
    evidence: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


LABELS = {
    "uptrend": "Uptrend structure",
    "downtrend": "Downtrend structure",
    "range": "Range-bound",
    "transition": "Transitioning",
    "unknown": "Unknown",
}


def find_swings(bars: Sequence[Bar], window: int = DEFAULT_WINDOW) -> List[SwingPoint]:
    points: List[SwingPoint] = []
    if len(bars) < window * 2 + 1:
        return points
    for i in range(window, len(bars) - window):
        left, right, bar = bars[i - window : i], bars[i + 1 : i + 1 + window], bars[i]
        if all(bar.high > b.high for b in left) and all(bar.high > b.high for b in right):
            points.append(SwingPoint(i, bar.day, bar.high, "high"))
        elif all(bar.low < b.low for b in left) and all(bar.low < b.low for b in right):
            points.append(SwingPoint(i, bar.day, bar.low, "low"))
    return points


def analyse_structure(
    bars: Sequence[Bar],
    window: int = DEFAULT_WINDOW,
    lookback: int = 120,
) -> StructureResult:
    result = StructureResult()
    if len(bars) < window * 2 + 2:
        result.unavailable.append(
            f"Structure needs at least {window * 2 + 2} candles; {len(bars)} available."
        )
        return result

    recent = list(bars[-lookback:]) if len(bars) > lookback else list(bars)
    points = find_swings(recent, window)
    result.swing_highs = [p for p in points if p.kind == "high"]
    result.swing_lows = [p for p in points if p.kind == "low"]

    price = recent[-1].close
    result.range_high = max(b.high for b in recent)
    result.range_low = min(b.low for b in recent)

    highs, lows = result.swing_highs, result.swing_lows
    if len(highs) >= 2:
        result.higher_highs = highs[-1].price > highs[-2].price
        result.lower_highs = highs[-1].price < highs[-2].price
    if len(lows) >= 2:
        result.higher_lows = lows[-1].price > lows[-2].price
        result.lower_lows = lows[-1].price < lows[-2].price

    if result.higher_highs and result.higher_lows:
        result.classification = "uptrend"
        result.evidence.append("Most recent swing high and swing low are both higher.")
    elif result.lower_highs and result.lower_lows:
        result.classification = "downtrend"
        result.evidence.append("Most recent swing high and swing low are both lower.")
    elif result.higher_lows and result.lower_highs:
        result.classification = "range"
        result.evidence.append("Higher lows against lower highs: price is compressing into a range.")
    elif result.higher_highs is None and result.higher_lows is None:
        result.unavailable.append(
            "Not enough swing points formed to classify structure."
        )
    else:
        result.classification = "transition"
        result.evidence.append("Swing highs and lows disagree; structure is in transition.")

    result.label = LABELS.get(result.classification, "Unknown")
    result.confirmed = len(points) >= CONFIRMED_MIN_POINTS
    if not result.confirmed and result.classification != "unknown":
        result.conflicts.append(
            f"Only {len(points)} swing point(s) in the window, so this reading is "
            f"tentative rather than confirmed."
        )

    # --- compression: Bollinger bandwidth near its own recent floor ---------
    widths = [w for w in bandwidth_series([b.close for b in recent], 20) if w is not None]
    if len(widths) >= 40:
        current = widths[-1]
        floor = min(widths[-60:]) if len(widths) >= 60 else min(widths)
        ceiling = max(widths[-60:]) if len(widths) >= 60 else max(widths)
        span = ceiling - floor
        result.compression = bool(span and (current - floor) / span < 0.25)
        if result.compression:
            result.evidence.append(
                f"Range is compressing: Bollinger bandwidth {current:.2f}% sits near the "
                f"bottom of its recent {floor:.2f}-{ceiling:.2f}% range."
            )
    else:
        result.unavailable.append("Compression needs about 60 candles of bandwidth history.")

    # --- recent breakout / breakdown of the prior range --------------------
    if len(recent) > 25:
        prior = recent[:-5]
        prior_high = max(b.high for b in prior)
        prior_low = min(b.low for b in prior)
        last_five = recent[-5:]
        if any(b.close > prior_high for b in last_five):
            result.recent_breakout = True
            result.evidence.append(
                f"Price closed above the prior {len(prior)}-candle high of {prior_high:,.2f} "
                f"within the last five sessions."
            )
        if any(b.close < prior_low for b in last_five):
            result.recent_breakdown = True
            result.conflicts.append(
                f"Price closed below the prior {len(prior)}-candle low of {prior_low:,.2f} "
                f"within the last five sessions."
            )

    # --- pullback depth from the recent high -------------------------------
    recent_high = max(b.high for b in recent[-40:]) if len(recent) >= 10 else None
    if recent_high:
        result.pullback_pct = round((price - recent_high) / recent_high * 100.0, 2)

    # --- structure shift ----------------------------------------------------
    if result.classification == "uptrend" and result.recent_breakdown:
        result.structure_shift = "uptrend_at_risk"
        result.conflicts.append("An uptrend structure that breaks its range low is at risk.")
    elif result.classification == "downtrend" and result.recent_breakout:
        result.structure_shift = "downtrend_challenged"
        result.evidence.append("A downtrend structure breaking its range high may be turning.")

    atr_value = atr(recent, 14)
    if atr_value is None:
        result.unavailable.append("ATR unavailable, so zone tolerances fall back to percentages.")
    return result
