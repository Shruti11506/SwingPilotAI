"""Support and resistance as zones, not exact prices.

Swing points are clustered into bands; a single historical print is not a
"level", and presenting one to three decimal places would be false precision.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from app.core.market_config import LEVEL_CLUSTER_PCT, LEVEL_SWING_WINDOW, MAX_LEVELS_PER_SIDE
from app.analysis.trend import find_swing_points
from app.data.base import Bar


@dataclass
class Zone:
    lower: float
    upper: float
    touches: int
    kind: str  # "support" | "resistance"
    distance_pct: Optional[float] = None

    @property
    def mid(self) -> float:
        return (self.lower + self.upper) / 2.0


@dataclass
class LevelsResult:
    price: Optional[float] = None
    support: List[Zone] = field(default_factory=list)
    resistance: List[Zone] = field(default_factory=list)
    breakout_level: Optional[float] = None
    breakdown_level: Optional[float] = None
    evidence: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


def _cluster(prices: Sequence[float], tolerance_pct: float) -> List[tuple]:
    """Group nearby prices into (lower, upper, count) bands."""
    if not prices:
        return []
    ordered = sorted(prices)
    groups: List[List[float]] = [[ordered[0]]]
    for price in ordered[1:]:
        reference = groups[-1][-1]
        if reference and abs(price - reference) / reference * 100.0 <= tolerance_pct:
            groups[-1].append(price)
        else:
            groups.append([price])
    return [(min(g), max(g), len(g)) for g in groups]


def find_levels(
    bars: Sequence[Bar],
    lookback: int = 180,
    swing_window: int = LEVEL_SWING_WINDOW,
    tolerance_pct: float = LEVEL_CLUSTER_PCT,
) -> LevelsResult:
    result = LevelsResult()
    if len(bars) < swing_window * 2 + 2:
        result.unavailable.append(
            f"Support and resistance need at least {swing_window * 2 + 2} bars; got {len(bars)}."
        )
        return result

    window = bars[-lookback:] if len(bars) > lookback else list(bars)
    price = window[-1].close
    result.price = price

    points = find_swing_points(window, swing_window)
    highs = [p.price for p in points if p.kind == "high"]
    lows = [p.price for p in points if p.kind == "low"]

    if not points:
        result.unavailable.append(
            "No swing points formed in the lookback window, so no zones were derived."
        )
        return result

    for lower, upper, touches in _cluster(highs, tolerance_pct):
        if lower > price:
            result.resistance.append(Zone(lower, upper, touches, "resistance"))
    for lower, upper, touches in _cluster(lows, tolerance_pct):
        if upper < price:
            result.support.append(Zone(lower, upper, touches, "support"))

    # Nearest first, and more touches means a more respected zone.
    result.resistance.sort(key=lambda z: z.mid)
    result.support.sort(key=lambda z: z.mid, reverse=True)
    result.resistance = result.resistance[:MAX_LEVELS_PER_SIDE]
    result.support = result.support[:MAX_LEVELS_PER_SIDE]

    for zone in result.resistance + result.support:
        zone.distance_pct = round((zone.mid - price) / price * 100.0, 2)

    if result.resistance:
        result.breakout_level = round(result.resistance[0].upper, 2)
        result.evidence.append(
            f"Nearest resistance zone {result.resistance[0].lower:.0f}–"
            f"{result.resistance[0].upper:.0f} ({result.resistance[0].touches} touches)."
        )
    else:
        result.evidence.append("Price is above every clustered swing high in the window.")

    if result.support:
        result.breakdown_level = round(result.support[0].lower, 2)
        result.evidence.append(
            f"Nearest support zone {result.support[0].lower:.0f}–"
            f"{result.support[0].upper:.0f} ({result.support[0].touches} touches)."
        )
    else:
        result.evidence.append("Price is below every clustered swing low in the window.")

    result.evidence.append(
        "Zones are derived from clustered swing points and are approximate, not exact levels."
    )
    return result
