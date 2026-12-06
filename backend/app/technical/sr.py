"""Support and resistance zones (section 10).

Algorithm, stated plainly:
  1. Detect swing pivots with a configurable fractal window.
  2. Cluster pivots whose prices fall within an ATR-based tolerance, so the zone
     width adapts to how much the stock actually moves.
  3. Score each cluster on touches, recency and reaction strength.
  4. Merge overlapping zones and keep only the strongest few per side.

Zones, never single prices: a historical print is not a level.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Sequence

from app.analysis.indicators import atr
from app.data.base import Bar
from app.technical.structure import SwingPoint, find_swings

DEFAULT_WINDOW = 5
#: Cluster tolerance as a multiple of ATR, with a percentage floor and ceiling.
ATR_TOLERANCE_MULTIPLE = 0.75
MIN_TOLERANCE_PCT = 0.4
MAX_TOLERANCE_PCT = 3.0
MAX_ZONES_PER_SIDE = 4


@dataclass
class Zone:
    kind: str                 # support | resistance
    lower: float
    upper: float
    mid: float
    touches: int
    strength: float           # 0-100
    last_touch: Optional[date] = None
    recency_candles: Optional[int] = None
    distance_pct: Optional[float] = None
    reaction_pct: Optional[float] = None
    evidence: str = ""

    @property
    def width_pct(self) -> float:
        return (self.upper - self.lower) / self.mid * 100.0 if self.mid else 0.0


@dataclass
class LevelsResult:
    price: Optional[float] = None
    support: List[Zone] = field(default_factory=list)
    resistance: List[Zone] = field(default_factory=list)
    nearest_support: Optional[Zone] = None
    nearest_resistance: Optional[Zone] = None
    recent_high: Optional[float] = None
    recent_low: Optional[float] = None
    breakout_level: Optional[float] = None
    breakdown_level: Optional[float] = None
    tolerance_pct: Optional[float] = None
    method: str = ""
    evidence: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


def _reaction_after(bars: Sequence[Bar], point: SwingPoint, horizon: int = 10) -> Optional[float]:
    """How far price travelled away from a pivot afterwards, in percent."""
    tail = bars[point.index + 1 : point.index + 1 + horizon]
    if not tail or not point.price:
        return None
    if point.kind == "high":
        return abs(min(b.low for b in tail) - point.price) / point.price * 100.0
    return abs(max(b.high for b in tail) - point.price) / point.price * 100.0


def find_zones(
    bars: Sequence[Bar],
    window: int = DEFAULT_WINDOW,
    lookback: int = 250,
    max_per_side: int = MAX_ZONES_PER_SIDE,
) -> LevelsResult:
    result = LevelsResult()
    if len(bars) < window * 2 + 10:
        result.unavailable.append(
            f"Support and resistance need at least {window * 2 + 10} candles; "
            f"{len(bars)} available."
        )
        return result

    recent = list(bars[-lookback:]) if len(bars) > lookback else list(bars)
    price = recent[-1].close
    result.price = round(price, 2)
    result.recent_high = round(max(b.high for b in recent[-40:]), 2)
    result.recent_low = round(min(b.low for b in recent[-40:]), 2)

    # --- tolerance from ATR, bounded so it stays sane -----------------------
    atr_value = atr(recent, 14)
    if atr_value and price:
        tolerance_pct = (atr_value * ATR_TOLERANCE_MULTIPLE) / price * 100.0
        source = f"{ATR_TOLERANCE_MULTIPLE}x ATR"
    else:
        tolerance_pct = 1.0
        source = "a 1% fallback (ATR unavailable)"
    tolerance_pct = max(MIN_TOLERANCE_PCT, min(MAX_TOLERANCE_PCT, tolerance_pct))
    result.tolerance_pct = round(tolerance_pct, 3)
    result.method = (
        f"Fractal pivots (window {window}) clustered within {tolerance_pct:.2f}% "
        f"(from {source}), scored on touches, recency and reaction strength."
    )

    pivots = find_swings(recent, window)
    if not pivots:
        result.unavailable.append("No swing pivots formed, so no zones could be derived.")
        return result

    total = len(recent)
    for kind, pivot_kind in (("resistance", "high"), ("support", "low")):
        points = [p for p in pivots if p.kind == pivot_kind]
        if not points:
            continue
        points.sort(key=lambda p: p.price)

        clusters: List[List[SwingPoint]] = [[points[0]]]
        for point in points[1:]:
            reference = clusters[-1][-1].price
            if reference and abs(point.price - reference) / reference * 100.0 <= tolerance_pct:
                clusters[-1].append(point)
            else:
                clusters.append([point])

        zones: List[Zone] = []
        for cluster in clusters:
            lower = min(p.price for p in cluster)
            upper = max(p.price for p in cluster)
            mid = (lower + upper) / 2.0
            last = max(cluster, key=lambda p: p.index)
            recency = total - last.index
            reactions = [r for r in (_reaction_after(recent, p) for p in cluster) if r is not None]
            reaction = sum(reactions) / len(reactions) if reactions else None

            # Strength: touches dominate, recency and reaction refine.
            touch_score = min(1.0, (len(cluster) - 1) / 3.0)
            recency_score = max(0.0, 1.0 - recency / max(1, total))
            reaction_score = min(1.0, (reaction or 0.0) / 8.0)
            strength = 100.0 * (0.5 * touch_score + 0.3 * recency_score + 0.2 * reaction_score)

            zones.append(Zone(
                kind=kind,
                lower=round(lower, 2),
                upper=round(upper, 2),
                mid=round(mid, 2),
                touches=len(cluster),
                strength=round(strength, 1),
                last_touch=last.day,
                recency_candles=recency,
                distance_pct=round((mid - price) / price * 100.0, 2) if price else None,
                reaction_pct=round(reaction, 2) if reaction is not None else None,
                evidence=(
                    f"{len(cluster)} pivot(s) between {lower:,.2f} and {upper:,.2f}; "
                    f"last touched {last.day} ({recency} candles ago)"
                    + (f"; average reaction {reaction:.1f}%." if reaction is not None else ".")
                ),
            ))

        # Keep only zones on the correct side of price, strongest first.
        if kind == "resistance":
            zones = [z for z in zones if z.mid > price]
            zones.sort(key=lambda z: (-z.strength, z.mid))
            result.resistance = _merge(zones)[:max_per_side]
        else:
            zones = [z for z in zones if z.mid < price]
            zones.sort(key=lambda z: (-z.strength, -z.mid))
            result.support = _merge(zones)[:max_per_side]

    if result.resistance:
        result.nearest_resistance = min(result.resistance, key=lambda z: z.mid)
        result.breakout_level = result.nearest_resistance.upper
        result.evidence.append(
            f"Nearest resistance {result.nearest_resistance.lower:,.2f}-"
            f"{result.nearest_resistance.upper:,.2f} "
            f"({result.nearest_resistance.touches} touches, strength "
            f"{result.nearest_resistance.strength:.0f}/100)."
        )
    else:
        result.evidence.append("Price is above every clustered pivot: no overhead resistance.")

    if result.support:
        result.nearest_support = max(result.support, key=lambda z: z.mid)
        result.breakdown_level = result.nearest_support.lower
        result.evidence.append(
            f"Nearest support {result.nearest_support.lower:,.2f}-"
            f"{result.nearest_support.upper:,.2f} "
            f"({result.nearest_support.touches} touches, strength "
            f"{result.nearest_support.strength:.0f}/100)."
        )
    else:
        result.evidence.append("Price is below every clustered pivot: no support identified.")

    result.evidence.append(
        "Zones are approximate price areas derived from history, not exact levels, "
        "and they are not guarantees."
    )
    return result


def _merge(zones: List[Zone]) -> List[Zone]:
    """Fold overlapping zones into one, keeping the stronger evidence."""
    merged: List[Zone] = []
    for zone in sorted(zones, key=lambda z: z.lower):
        if merged and zone.lower <= merged[-1].upper:
            previous = merged[-1]
            previous.upper = max(previous.upper, zone.upper)
            previous.lower = min(previous.lower, zone.lower)
            previous.mid = round((previous.lower + previous.upper) / 2.0, 2)
            previous.touches += zone.touches
            previous.strength = round(max(previous.strength, zone.strength), 1)
            previous.evidence += f" Merged with an overlapping zone ({zone.touches} pivots)."
        else:
            merged.append(zone)
    merged.sort(key=lambda z: -z.strength)
    return merged
