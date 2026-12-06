"""Transparent candidate ranking.

Each component is normalised to 0-1, multiplied by the profile's weight, and the
weighted mean is reported as a 0-100 screening score. Components with no data
are dropped and the remaining weights renormalised, then a data-quality factor
is applied so a thinly-evidenced candidate cannot outrank a fully-evidenced one
on the strength of two lucky components.

The score is a SCREENING RANK, not a probability. 82 does not mean "82% chance
of profit" and the API says so in every response.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.scanner.metrics import StockMetrics

SCORE_DISCLAIMER = (
    "A screening score, not a probability of profit. It ranks how well a stock "
    "matches this profile's criteria today."
)

COMPONENT_LABELS = {
    "trend_strength": "Trend strength",
    "relative_strength": "Relative strength",
    "momentum": "Momentum",
    "volume_confirmation": "Volume confirmation",
    "price_structure": "Price structure",
    "liquidity": "Liquidity",
    "breakout_proximity": "Breakout proximity",
    "volatility_suitability": "Volatility suitability",
}


@dataclass
class ComponentScore:
    key: str
    label: str
    value: Optional[float]      # 0-1, or None when unavailable
    weight: float
    contribution: Optional[float]  # points out of 100
    detail: str


@dataclass
class RankedScore:
    total: Optional[float]
    components: List[ComponentScore] = field(default_factory=list)
    positives: List[str] = field(default_factory=list)
    concerns: List[str] = field(default_factory=list)
    data_quality: float = 1.0
    coverage: float = 0.0
    disclaimer: str = SCORE_DISCLAIMER


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _scale(value: Optional[float], low: float, high: float) -> Optional[float]:
    """Map a value onto 0-1 across [low, high]."""
    if value is None or high == low:
        return None
    return _clamp01((value - low) / (high - low))


def _trend_strength(m: StockMetrics):
    if m.trend_score is None:
        return None, "Trend score unavailable."
    return _clamp01((m.trend_score + 1.0) / 2.0), f"Trend score {m.trend_score:+.2f} ({m.trend_label})."


def _relative_strength(m: StockMetrics):
    rs = m.relative_strength.get("1m")
    if rs is None:
        return None, "No benchmark comparison available."
    return _scale(rs, -10.0, 10.0), f"{rs:+.2f}% versus the benchmark over one month."


def _momentum(m: StockMetrics):
    if m.momentum_pct is None:
        return None, "Momentum unavailable."
    return _scale(m.momentum_pct, -15.0, 15.0), f"20-day change {m.momentum_pct:+.2f}%."


def _volume_confirmation(m: StockMetrics):
    if m.relative_volume is None:
        return None, "Relative volume unavailable."
    return _scale(m.relative_volume, 0.5, 2.5), f"Volume {m.relative_volume:.2f}x its 20-day average."


def _price_structure(m: StockMetrics):
    if m.structure is None and m.above_ema50 is None:
        return None, "Structure unavailable."
    score = 0.0
    parts = 0
    if m.structure is not None:
        score += {"higher_highs_higher_lows": 1.0, "consolidation": 0.5,
                  "expanding_range": 0.4, "mixed": 0.4,
                  "lower_highs_lower_lows": 0.0}.get(m.structure, 0.4)
        parts += 1
    for flag in (m.above_ema20, m.above_ema50, m.above_ema200):
        if flag is not None:
            score += 1.0 if flag else 0.0
            parts += 1
    value = score / parts if parts else None
    detail = f"Structure {m.structure.replace('_', ' ')}." if m.structure else "Structure unknown."
    return value, detail


def _liquidity(m: StockMetrics):
    if m.avg_traded_value20 is None:
        return None, "Traded value unavailable."
    # ₹1 crore is thin, ₹50 crore is comfortable for retail swing sizes.
    return (
        _scale(m.avg_traded_value20, 10_000_000, 500_000_000),
        f"₹{m.avg_traded_value20:,.0f} average daily traded value.",
    )


def _breakout_proximity(m: StockMetrics):
    if m.distance_to_resistance_pct is None:
        if m.pct_from_52w_high is not None and m.pct_from_52w_high > -3:
            return 1.0, "No overhead resistance: price is at the top of its range."
        return None, "No resistance zone identified."
    distance = m.distance_to_resistance_pct
    if distance <= 0:
        return 0.9, "Price is already through the nearest resistance zone."
    # Nearer is better, out to 10%.
    return _clamp01(1.0 - distance / 10.0), f"Resistance is {distance:.2f}% overhead."


def _volatility_suitability(m: StockMetrics):
    if m.atr_pct is None:
        return None, "ATR unavailable."
    # A swing trade needs movement, but not so much that stops are unusable.
    # Peak suitability around 2-3.5% ATR.
    atr = m.atr_pct
    if atr < 1.0:
        value = _clamp01(atr / 1.0) * 0.6
        note = "very quiet; moves may be too small to be worth the risk"
    elif atr <= 3.5:
        value = 1.0
        note = "a workable swing range"
    else:
        value = _clamp01(1.0 - (atr - 3.5) / 6.5)
        note = "wide; stops must be further away"
    return value, f"ATR {atr:.2f}% of price ({note})."


SCORERS = {
    "trend_strength": _trend_strength,
    "relative_strength": _relative_strength,
    "momentum": _momentum,
    "volume_confirmation": _volume_confirmation,
    "price_structure": _price_structure,
    "liquidity": _liquidity,
    "breakout_proximity": _breakout_proximity,
    "volatility_suitability": _volatility_suitability,
}


def _data_quality(m: StockMetrics) -> float:
    """1.0 for a full history, scaling down for thin or incomplete data."""
    factor = 1.0
    if m.bars_available < 252:
        factor *= 0.85 + 0.15 * min(1.0, m.bars_available / 252)
    if m.ema200 is None:
        factor *= 0.95
    if m.relative_strength.get("1m") is None:
        factor *= 0.92
    if m.avg_volume20 is None:
        factor *= 0.90
    return round(factor, 4)


def score_candidate(m: StockMetrics, weights: Dict[str, float]) -> RankedScore:
    result = RankedScore(total=None)
    usable_weight = 0.0
    weighted_sum = 0.0

    for key, weight in weights.items():
        scorer = SCORERS.get(key)
        if scorer is None:
            continue
        value, detail = scorer(m)
        if value is None:
            result.components.append(
                ComponentScore(key, COMPONENT_LABELS.get(key, key), None, weight, None, detail)
            )
            continue
        usable_weight += weight
        weighted_sum += weight * value
        result.components.append(
            ComponentScore(
                key,
                COMPONENT_LABELS.get(key, key),
                round(value, 4),
                weight,
                round(value * weight * 100.0, 2),
                detail,
            )
        )

    if usable_weight == 0:
        result.concerns.append("No scoring component could be calculated for this stock.")
        return result

    result.coverage = round(usable_weight / sum(weights.values()), 4)
    result.data_quality = _data_quality(m)
    raw = weighted_sum / usable_weight
    result.total = round(raw * 100.0 * result.data_quality, 1)

    # --- plain-language explanation ---------------------------------------
    ranked = sorted(
        (c for c in result.components if c.value is not None),
        key=lambda c: c.value,
        reverse=True,
    )
    for component in ranked:
        if component.value >= 0.65:
            result.positives.append(f"{component.label}: {component.detail}")
        elif component.value <= 0.35:
            result.concerns.append(f"{component.label}: {component.detail}")

    if m.pct_from_52w_high is not None and m.pct_from_52w_high > -1.0:
        result.concerns.append(
            "Price is at its 52-week high, so an entry here is extended."
        )
    if m.rsi14 is not None and m.rsi14 > 75:
        result.concerns.append(f"RSI {m.rsi14:.1f} is stretched.")
    if m.atr_pct is not None and m.atr_pct > 5:
        result.concerns.append(f"ATR {m.atr_pct:.2f}% means a wide stop is required.")
    if result.coverage < 1.0:
        missing = [c.label for c in result.components if c.value is None]
        result.concerns.append(
            f"Scored on {result.coverage:.0%} of the usual components; no data for "
            f"{', '.join(missing)}."
        )
    if result.data_quality < 0.95:
        result.concerns.append(
            f"Score reduced by a data-quality factor of {result.data_quality:.2f} "
            f"({m.bars_available} bars available)."
        )
    return result
