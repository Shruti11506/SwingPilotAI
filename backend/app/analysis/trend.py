"""Market trend engine.

Deterministic and documented: the classification is produced by the rules below
and nothing else. An LLM may later *explain* this output, but never produce it.

Scoring (each component is -1, 0 or +1, then weighted):
  price vs EMA20 / EMA50 / EMA200  - where price sits in the moving-average stack
  EMA alignment                    - 20 > 50 > 200 (or the inverse)
  swing structure                  - higher highs and higher lows, or the inverse
  momentum                         - rate of change over the lookback
The weighted score maps onto five bands.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.core.market_config import EMA_PERIODS, TREND_STRUCTURE_LOOKBACK, TREND_SWING_WINDOW
from app.analysis.indicators import ema, pct_change
from app.data.base import Bar

TREND_WEIGHTS: Dict[str, float] = {
    "price_vs_emas": 0.35,
    "ema_alignment": 0.25,
    "structure": 0.25,
    "momentum": 0.15,
}

TREND_BANDS = [
    (0.60, "strong_bullish", "Strong bullish"),
    (0.20, "bullish", "Bullish"),
    (-0.20, "neutral", "Neutral"),
    (-0.60, "bearish", "Bearish"),
    (-1.01, "strong_bearish", "Strong bearish"),
]


@dataclass
class SwingPoint:
    index: int
    price: float
    kind: str  # "high" | "low"


@dataclass
class TrendResult:
    classification: str
    label: str
    score: float
    emas: Dict[str, Optional[float]]
    components: Dict[str, Optional[float]] = field(default_factory=dict)
    evidence: List[str] = field(default_factory=list)
    structure: Optional[str] = None
    momentum_pct: Optional[float] = None
    insufficient_data: bool = False


def find_swing_points(bars: Sequence[Bar], window: int = TREND_SWING_WINDOW) -> List[SwingPoint]:
    """Fractal swing highs/lows: an extreme with `window` lower bars either side."""
    points: List[SwingPoint] = []
    if len(bars) < window * 2 + 1:
        return points
    for i in range(window, len(bars) - window):
        left = bars[i - window : i]
        right = bars[i + 1 : i + 1 + window]
        bar = bars[i]
        if all(bar.high > b.high for b in left) and all(bar.high > b.high for b in right):
            points.append(SwingPoint(i, bar.high, "high"))
        elif all(bar.low < b.low for b in left) and all(bar.low < b.low for b in right):
            points.append(SwingPoint(i, bar.low, "low"))
    return points


def describe_structure(bars: Sequence[Bar], lookback: int = TREND_STRUCTURE_LOOKBACK) -> Optional[str]:
    """Classify recent price structure from the last two swing highs and lows."""
    window = bars[-lookback:] if len(bars) > lookback else list(bars)
    points = find_swing_points(window)
    highs = [p for p in points if p.kind == "high"]
    lows = [p for p in points if p.kind == "low"]
    if len(highs) < 2 or len(lows) < 2:
        return None

    higher_high = highs[-1].price > highs[-2].price
    higher_low = lows[-1].price > lows[-2].price
    lower_high = highs[-1].price < highs[-2].price
    lower_low = lows[-1].price < lows[-2].price

    if higher_high and higher_low:
        return "higher_highs_higher_lows"
    if lower_high and lower_low:
        return "lower_highs_lower_lows"
    if higher_low and lower_high:
        return "consolidation"
    if lower_low and higher_high:
        return "expanding_range"
    return "mixed"


_STRUCTURE_SCORE = {
    "higher_highs_higher_lows": 1.0,
    "lower_highs_lower_lows": -1.0,
    "consolidation": 0.0,
    "expanding_range": 0.0,
    "mixed": 0.0,
}


def _band(score: float) -> tuple:
    for bound, key, label in TREND_BANDS:
        if score >= bound:
            return key, label
    return TREND_BANDS[-1][1], TREND_BANDS[-1][2]


def classify_trend(bars: Sequence[Bar], momentum_lookback: int = 20) -> TrendResult:
    closes = [b.close for b in bars]
    emas: Dict[str, Optional[float]] = {f"ema{p}": ema(closes, p) for p in EMA_PERIODS}

    if len(bars) < 2:
        return TrendResult(
            classification="neutral",
            label="Neutral",
            score=0.0,
            emas=emas,
            evidence=["Not enough price history to classify a trend."],
            insufficient_data=True,
        )

    price = closes[-1]
    components: Dict[str, Optional[float]] = {}
    evidence: List[str] = []

    # 1. Price against each available moving average.
    available = [(name, value) for name, value in emas.items() if value is not None]
    if available:
        above = sum(1 for _, value in available if price > value)
        components["price_vs_emas"] = (2.0 * above / len(available)) - 1.0
        evidence.append(
            f"Price is above {above} of {len(available)} moving averages "
            f"({', '.join(name.upper() for name, _ in available)})."
        )
    else:
        components["price_vs_emas"] = None

    # 2. Moving-average alignment.
    e20, e50, e200 = emas.get("ema20"), emas.get("ema50"), emas.get("ema200")
    if e20 is not None and e50 is not None:
        if e200 is not None:
            if e20 > e50 > e200:
                components["ema_alignment"] = 1.0
                evidence.append("Moving averages stacked bullishly (20 > 50 > 200).")
            elif e20 < e50 < e200:
                components["ema_alignment"] = -1.0
                evidence.append("Moving averages stacked bearishly (20 < 50 < 200).")
            else:
                components["ema_alignment"] = 0.0
                evidence.append("Moving averages are tangled — no clean alignment.")
        else:
            components["ema_alignment"] = 1.0 if e20 > e50 else -1.0
            evidence.append(
                f"EMA20 is {'above' if e20 > e50 else 'below'} EMA50 (200-day history unavailable)."
            )
    else:
        components["ema_alignment"] = None

    # 3. Swing structure.
    structure = describe_structure(bars)
    components["structure"] = _STRUCTURE_SCORE.get(structure) if structure else None
    if structure:
        evidence.append(f"Price structure reads as {structure.replace('_', ' ')}.")
    else:
        evidence.append("Not enough swing points to read price structure.")

    # 4. Momentum.
    momentum = None
    if len(closes) > momentum_lookback:
        momentum = pct_change(closes[-1], closes[-1 - momentum_lookback])
        if momentum is not None:
            components["momentum"] = max(-1.0, min(1.0, momentum / 5.0))
            evidence.append(f"{momentum_lookback}-day change is {momentum:+.2f}%.")
    if "momentum" not in components:
        components["momentum"] = None

    usable = {k: v for k, v in components.items() if v is not None}
    if not usable:
        return TrendResult(
            classification="neutral",
            label="Neutral",
            score=0.0,
            emas=emas,
            components=components,
            evidence=evidence + ["Too little data for any trend component."],
            structure=structure,
            momentum_pct=momentum,
            insufficient_data=True,
        )

    # Re-weight across whatever components are available, so a missing EMA200
    # reduces confidence rather than silently scoring zero.
    weight_total = sum(TREND_WEIGHTS[k] for k in usable)
    score = sum(TREND_WEIGHTS[k] * v for k, v in usable.items()) / weight_total
    key, label = _band(score)

    return TrendResult(
        classification=key,
        label=label,
        score=round(score, 4),
        emas=emas,
        components=components,
        evidence=evidence,
        structure=structure,
        momentum_pct=round(momentum, 2) if momentum is not None else None,
        insufficient_data=len(usable) < len(TREND_WEIGHTS),
    )


def to_weekly(bars: Sequence[Bar]) -> List[Bar]:
    """Aggregate daily bars into weekly bars (ISO week)."""
    if not bars:
        return []
    weekly: List[Bar] = []
    bucket: List[Bar] = []
    current_key = None
    for bar in bars:
        key = bar.day.isocalendar()[:2]
        if current_key is None:
            current_key = key
        if key != current_key:
            weekly.append(_collapse(bucket))
            bucket = []
            current_key = key
        bucket.append(bar)
    if bucket:
        weekly.append(_collapse(bucket))
    return weekly


def _collapse(bucket: Sequence[Bar]) -> Bar:
    volumes = [b.volume for b in bucket if b.volume is not None]
    return Bar(
        day=bucket[-1].day,
        open=bucket[0].open,
        high=max(b.high for b in bucket),
        low=min(b.low for b in bucket),
        close=bucket[-1].close,
        volume=sum(volumes) if volumes else None,
    )
