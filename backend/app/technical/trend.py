"""Trend analysis (section 6).

No single indicator decides the trend. Six inputs are scored in -1..+1 and
weighted; components without data are dropped and the remaining weights
renormalised, which lowers confidence rather than silently scoring zero.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.analysis.indicators import adx, distance_pct, ema, ema_series, slope_pct, sma
from app.data.base import Bar
from app.technical.structure import StructureResult, analyse_structure

WEIGHTS: Dict[str, float] = {
    "price_vs_emas": 0.25,
    "ema_alignment": 0.20,
    "ema_slope": 0.20,
    "structure": 0.20,
    "consistency": 0.15,
}

BANDS = [
    (0.60, "strong_bullish", "Strong bullish"),
    (0.20, "bullish", "Bullish"),
    (-0.20, "neutral", "Neutral / mixed"),
    (-0.60, "bearish", "Bearish"),
    (-1.01, "strong_bearish", "Strong bearish"),
]

#: Wilder's conventional reading: below 20 there is no trend worth the name.
ADX_TRENDING = 20.0


@dataclass
class TrendComponent:
    key: str
    label: str
    score: Optional[float]
    weight: float
    detail: str


@dataclass
class TrendResult:
    classification: str = "neutral"
    label: str = "Neutral / mixed"
    score: Optional[float] = None
    confidence: float = 0.0
    short_term: Optional[str] = None
    medium_term: Optional[str] = None
    long_term: Optional[str] = None
    emas: Dict[str, Optional[float]] = field(default_factory=dict)
    smas: Dict[str, Optional[float]] = field(default_factory=dict)
    slopes: Dict[str, Optional[float]] = field(default_factory=dict)
    distances: Dict[str, Optional[float]] = field(default_factory=dict)
    alignment: Optional[str] = None
    adx: Optional[float] = None
    trend_strength: Optional[str] = None
    consistency_pct: Optional[float] = None
    deterioration: List[str] = field(default_factory=list)
    components: List[TrendComponent] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)
    structure: Optional[StructureResult] = None


def _band(score: float):
    for bound, key, label in BANDS:
        if score >= bound:
            return key, label
    return BANDS[-1][1], BANDS[-1][2]


def _direction(price: Optional[float], level: Optional[float]) -> Optional[str]:
    if price is None or level is None:
        return None
    return "up" if price > level else "down"


def analyse_trend(bars: Sequence[Bar], structure: Optional[StructureResult] = None) -> TrendResult:
    result = TrendResult()
    if len(bars) < 2:
        result.unavailable.append("Trend needs at least two candles.")
        return result

    closes = [b.close for b in bars]
    price = closes[-1]

    for period in (20, 50, 200):
        result.emas[f"ema{period}"] = ema(closes, period)
        result.smas[f"sma{period}"] = sma(closes, period)
        series = ema_series(closes, period)
        result.slopes[f"ema{period}"] = slope_pct(series, 10)
        result.distances[f"ema{period}"] = distance_pct(price, result.emas[f"ema{period}"])
        if result.emas[f"ema{period}"] is None:
            result.unavailable.append(f"EMA{period}: fewer than {period} candles.")

    e20, e50, e200 = (result.emas[f"ema{p}"] for p in (20, 50, 200))
    result.short_term = _direction(price, e20)
    result.medium_term = _direction(price, e50)
    result.long_term = _direction(price, e200)

    structure = structure or analyse_structure(bars)
    result.structure = structure

    components: List[TrendComponent] = []

    # 1. Price against each available moving average.
    available = [(name, value) for name, value in result.emas.items() if value is not None]
    if available:
        above = sum(1 for _n, v in available if price > v)
        score = (2.0 * above / len(available)) - 1.0
        components.append(TrendComponent(
            "price_vs_emas", "Price versus moving averages", score, WEIGHTS["price_vs_emas"],
            f"Price is above {above} of {len(available)} EMAs."))
    else:
        components.append(TrendComponent(
            "price_vs_emas", "Price versus moving averages", None,
            WEIGHTS["price_vs_emas"], "No moving average could be calculated."))

    # 2. Alignment.
    if e20 is not None and e50 is not None:
        if e200 is not None:
            if e20 > e50 > e200:
                result.alignment = "bullish"
                score, detail = 1.0, "EMAs stacked 20 > 50 > 200."
            elif e20 < e50 < e200:
                result.alignment = "bearish"
                score, detail = -1.0, "EMAs stacked 20 < 50 < 200."
            else:
                result.alignment = "mixed"
                score, detail = 0.0, "EMAs are not cleanly stacked."
        else:
            result.alignment = "bullish" if e20 > e50 else "bearish"
            score = 0.6 if e20 > e50 else -0.6
            detail = f"EMA20 is {'above' if e20 > e50 else 'below'} EMA50; EMA200 unavailable."
        components.append(TrendComponent("ema_alignment", "Moving-average alignment", score,
                                         WEIGHTS["ema_alignment"], detail))
    else:
        components.append(TrendComponent("ema_alignment", "Moving-average alignment", None,
                                         WEIGHTS["ema_alignment"], "Not enough history."))

    # 3. Slope: a rising average is different from price sitting above a flat one.
    slopes = [v for v in (result.slopes.get("ema20"), result.slopes.get("ema50")) if v is not None]
    if slopes:
        average = sum(slopes) / len(slopes)
        score = max(-1.0, min(1.0, average / 3.0))
        components.append(TrendComponent(
            "ema_slope", "Moving-average slope", score, WEIGHTS["ema_slope"],
            f"EMA20/50 slope averages {average:+.2f}% over 10 candles."))
        if abs(average) < 0.2:
            result.conflicts.append("Moving averages are close to flat, so the trend lacks drive.")
    else:
        components.append(TrendComponent("ema_slope", "Moving-average slope", None,
                                         WEIGHTS["ema_slope"], "Not enough history for a slope."))

    # 4. Structure.
    structure_score = {"uptrend": 1.0, "downtrend": -1.0, "range": 0.0,
                       "transition": 0.0}.get(structure.classification)
    components.append(TrendComponent(
        "structure", "Price structure", structure_score, WEIGHTS["structure"],
        structure.label if structure_score is not None else "Structure could not be read."))

    # 5. Consistency: share of recent candles closing above EMA20.
    series20 = ema_series(closes, 20)
    pairs = [(c, e) for c, e in zip(closes[-60:], series20[-60:]) if e is not None]
    if len(pairs) >= 20:
        above = sum(1 for c, e in pairs if c > e)
        pct = 100.0 * above / len(pairs)
        result.consistency_pct = round(pct, 1)
        components.append(TrendComponent(
            "consistency", "Trend consistency", (pct - 50.0) / 50.0, WEIGHTS["consistency"],
            f"{pct:.0f}% of the last {len(pairs)} candles closed above EMA20."))
    else:
        components.append(TrendComponent("consistency", "Trend consistency", None,
                                         WEIGHTS["consistency"], "Fewer than 20 comparable candles."))

    result.components = components
    usable = [c for c in components if c.score is not None]
    result.confidence = round(sum(c.weight for c in usable), 4)
    if not usable:
        result.unavailable.append("No trend component could be calculated.")
        return result

    total_weight = sum(c.weight for c in usable)
    score = sum(c.weight * c.score for c in usable) / total_weight
    result.score = round(score, 4)
    result.classification, result.label = _band(score)

    # --- strength, from ADX rather than from the direction score ------------
    adx_values = adx(bars, 14)
    if adx_values:
        result.adx = round(adx_values["adx"], 2)
        if result.adx >= 40:
            result.trend_strength = "very strong"
        elif result.adx >= 25:
            result.trend_strength = "strong"
        elif result.adx >= ADX_TRENDING:
            result.trend_strength = "moderate"
        else:
            result.trend_strength = "weak"
            result.conflicts.append(
                f"ADX is {result.adx:.1f}, below {ADX_TRENDING:.0f}: direction exists but "
                f"the trend is not strong, so breakout follow-through is less reliable."
            )
    else:
        result.unavailable.append("ADX: not enough candles.")

    # --- deterioration ------------------------------------------------------
    if result.classification in ("bullish", "strong_bullish"):
        if result.slopes.get("ema20") is not None and result.slopes["ema20"] < 0:
            result.deterioration.append("EMA20 has turned down while the trend still reads bullish.")
        if structure.recent_breakdown:
            result.deterioration.append("Price broke its recent range low.")
        if result.consistency_pct is not None and result.consistency_pct < 50:
            result.deterioration.append(
                f"Only {result.consistency_pct:.0f}% of recent candles closed above EMA20.")
    result.conflicts.extend(result.deterioration)

    for component in components:
        if component.score is None:
            continue
        line = f"{component.label}: {component.detail}"
        (result.evidence if component.score >= 0 else result.conflicts).append(line)

    if result.confidence < 1.0:
        missing = [c.label for c in components if c.score is None]
        result.unavailable.append(f"Trend scored on {result.confidence:.0%} of inputs; "
                                  f"no data for {', '.join(missing)}.")
    return result


def to_weekly_bars(bars: Sequence[Bar]) -> List[Bar]:
    """Aggregate daily candles into weekly ones (ISO week)."""
    from app.analysis.trend import to_weekly

    return to_weekly(bars)
