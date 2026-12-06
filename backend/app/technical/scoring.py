"""Technical setup score (section 14).

The brief proposed Trend 25 / Momentum 20 / Structure 20 / Volume 15 /
Relative strength 10 / Volatility 10. It asked for that framework to be reviewed
before implementation. Two changes were made, and both are deliberate:

1. **Trend and structure overlap.** The trend engine already consumes structure
   as one of its five weighted inputs, so scoring structure at a further 20
   points counts the same evidence twice. Structure drops to 15 and trend keeps
   25; what structure contributes here is the *confirmed / tentative* quality of
   the read, which the trend score does not capture.

2. **Data quality is a multiplier, not a component.** Awarding points for having
   data would let a thin-history stock out-score a well-evidenced one. Instead
   the weighted score is multiplied by a data-quality factor, so missing inputs
   can only reduce it.

Final weights: trend 25, momentum 20, structure 15, volume 15, relative strength
15, volatility suitability 10. Total 100.

The score is NOT a probability of profit. 85/100 does not mean an 85% chance of
anything; it means the chart matches this framework's definition of a healthy
swing candidate more closely than a stock scoring 40.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.technical.setups import AnalysisBundle

WEIGHTS: Dict[str, float] = {
    "trend": 25.0,
    "momentum": 20.0,
    "structure": 15.0,
    "volume": 15.0,
    "relative_strength": 15.0,
    "volatility": 10.0,
}

DISCLAIMER = (
    "A technical screening score, not a probability of profit. It measures how "
    "closely the chart matches this framework, nothing more."
)

INTERPRETATION = [
    (80, "The chart meets most of this framework's conditions."),
    (65, "A broadly constructive chart with some conditions unmet."),
    (50, "Mixed: roughly as many conditions fail as pass."),
    (35, "Weak: most conditions are not met."),
    (0, "The chart fails most of this framework's conditions."),
]


@dataclass
class ComponentScore:
    key: str
    label: str
    value: Optional[float]      # 0-1
    weight: float
    points: Optional[float]
    detail: str


@dataclass
class TechnicalScore:
    total: Optional[float] = None
    components: List[ComponentScore] = field(default_factory=list)
    positives: List[str] = field(default_factory=list)
    negatives: List[str] = field(default_factory=list)
    coverage: float = 0.0
    data_quality_factor: float = 1.0
    interpretation: str = ""
    disclaimer: str = DISCLAIMER
    weights: Dict[str, float] = field(default_factory=lambda: dict(WEIGHTS))


def _trend_component(b: AnalysisBundle):
    if b.trend.score is None:
        return None, "Trend could not be scored."
    value = (b.trend.score + 1.0) / 2.0
    if b.trend.trend_strength == "weak":
        value *= 0.85   # direction without strength is worth less
    return value, f"{b.trend.label} (score {b.trend.score:+.2f}, ADX {b.trend.adx})."


def _momentum_component(b: AnalysisBundle):
    if b.momentum.score is None:
        return None, "Momentum could not be scored."
    value = (b.momentum.score + 1.0) / 2.0
    if b.momentum.divergence == "bearish":
        value *= 0.8
    return value, f"{b.momentum.label} (score {b.momentum.score:+.2f})."


def _structure_component(b: AnalysisBundle):
    mapping = {"uptrend": 1.0, "range": 0.5, "transition": 0.4, "downtrend": 0.0}
    base = mapping.get(b.structure.classification)
    if base is None:
        return None, "Structure could not be read."
    if not b.structure.confirmed:
        base *= 0.8
    return base, (
        f"{b.structure.label}, "
        f"{'confirmed' if b.structure.confirmed else 'tentative'}."
    )


def _volume_component(b: AnalysisBundle):
    if b.volume.relative is None:
        return None, "No usable volume data."
    mapping = {
        "strong_expansion": 1.0, "above_average": 0.8, "normal": 0.55,
        "below_average": 0.35, "contraction": 0.2,
    }
    value = mapping.get(b.volume.classification, 0.5)
    # Expansion on a down candle is not a positive.
    if b.volume.price_change_pct is not None and b.volume.price_change_pct < 0 and value > 0.5:
        value = 0.4
    return value, f"{b.volume.label} ({b.volume.relative:.2f}x average)."


def _relative_strength_component(b: AnalysisBundle):
    if b.relative_strength_1m is None:
        return None, "No benchmark comparison available."
    value = max(0.0, min(1.0, (b.relative_strength_1m + 10.0) / 20.0))
    return value, f"{b.relative_strength_1m:+.2f}% versus the index over a month."


def _volatility_component(b: AnalysisBundle):
    if b.volatility.atr_pct is None:
        return None, "ATR unavailable."
    atr_pct = b.volatility.atr_pct
    if atr_pct < 1.0:
        value, note = 0.5, "very quiet; swing moves may be too small"
    elif atr_pct <= 3.5:
        value, note = 1.0, "a workable swing range"
    elif atr_pct <= 6.0:
        value, note = 0.6, "wide; stops must be further away"
    else:
        value, note = 0.25, "very wide; position sizes must shrink sharply"
    return value, f"ATR {atr_pct:.2f}% of price ({note})."


SCORERS = {
    "trend": ("Trend", _trend_component),
    "momentum": ("Momentum", _momentum_component),
    "structure": ("Price structure", _structure_component),
    "volume": ("Volume confirmation", _volume_component),
    "relative_strength": ("Relative strength", _relative_strength_component),
    "volatility": ("Volatility suitability", _volatility_component),
}


def score_technicals(b: AnalysisBundle, data_quality_factor: float = 1.0) -> TechnicalScore:
    result = TechnicalScore(data_quality_factor=round(data_quality_factor, 4))
    usable_weight = 0.0
    weighted = 0.0

    for key, weight in WEIGHTS.items():
        label, scorer = SCORERS[key]
        value, detail = scorer(b)
        if value is None:
            result.components.append(ComponentScore(key, label, None, weight, None, detail))
            continue
        value = max(0.0, min(1.0, value))
        usable_weight += weight
        weighted += weight * value
        result.components.append(
            ComponentScore(key, label, round(value, 4), weight, round(value * weight, 2), detail)
        )
        line = f"{label}: {detail}"
        if value >= 0.65:
            result.positives.append(line)
        elif value <= 0.4:
            result.negatives.append(line)

    if usable_weight == 0:
        result.negatives.append("No scoring component could be calculated.")
        return result

    result.coverage = round(usable_weight / sum(WEIGHTS.values()), 4)
    raw = weighted / usable_weight * 100.0
    result.total = round(raw * data_quality_factor, 1)

    for bound, text in INTERPRETATION:
        if result.total >= bound:
            result.interpretation = text
            break

    if result.coverage < 1.0:
        missing = [c.label for c in result.components if c.value is None]
        result.negatives.append(
            f"Scored on {result.coverage:.0%} of components; no data for {', '.join(missing)}."
        )
    if data_quality_factor < 1.0:
        result.negatives.append(
            f"Score reduced by a data-quality factor of {data_quality_factor:.2f}."
        )
    return result
