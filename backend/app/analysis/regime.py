"""Unified market regime engine.

Deterministic by construction: identical inputs always give an identical
classification, and every number in the result traces back to a rule below.

Method
------
Four components each produce a score in [-1, +1]:

  daily_trend          0.30   NIFTY 50 daily trend score
  weekly_trend         0.25   NIFTY 50 weekly trend score
  breadth              0.25   (% of constituents above EMA50 - 50) / 50
  sector_participation 0.20   (2 x share of sectors outperforming) - 1

The weighted mean maps to a band (see REGIME_BANDS). Components with no data are
dropped and the remaining weights renormalised, so missing inputs lower
confidence rather than silently scoring zero.

Override: when volatility sits at or above VOLATILITY_OVERRIDE_PERCENTILE of its
own one-year range, the regime becomes "high_volatility" regardless of direction.
Volatility is not direction - this flags an unreliable environment, not a bearish
one.

Limitations
-----------
* Breadth is computed from the configured universe, not the whole market.
* Sector participation uses sector indices, which are capitalisation weighted.
* Everything is end-of-day. Nothing here reacts intraday.
* Thresholds are judgement, not fitted to data. They are configurable and have
  not been validated against historical outcomes.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.core.market_config import (
    REGIME_BANDS,
    REGIME_WEIGHTS,
    VOLATILITY_OVERRIDE_PERCENTILE,
)

POSTURES = {
    "aggressive": (
        "AGGRESSIVE",
        "Conditions are broadly favourable for considering new swing setups.",
    ),
    "selective": (
        "SELECTIVE",
        "Opportunities exist but need stronger confirmation than usual.",
    ),
    "defensive": (
        "DEFENSIVE",
        "Prioritise risk control and reduce exposure.",
    ),
    "no_edge": (
        "NO CLEAR EDGE",
        "Conditions are unreliable. Avoid forcing trades.",
    ),
}


@dataclass
class RegimeComponent:
    key: str
    label: str
    score: Optional[float]
    weight: float
    detail: str
    available: bool = True


@dataclass
class RegimeResult:
    classification: str
    label: str
    score: Optional[float]
    confidence: float
    components: List[RegimeComponent] = field(default_factory=list)
    posture: str = "no_edge"
    posture_label: str = "NO CLEAR EDGE"
    posture_detail: str = ""
    volatility_override: bool = False
    evidence: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    weights: Dict[str, float] = field(default_factory=lambda: dict(REGIME_WEIGHTS))


def _band(score: float) -> tuple:
    for bound, key, label in REGIME_BANDS:
        if score >= bound:
            return key, label
    return REGIME_BANDS[-1][1], REGIME_BANDS[-1][2]


def _posture(regime_key: str, volatility_override: bool, confidence: float) -> str:
    if volatility_override:
        return "no_edge"
    if confidence < 0.5:
        return "no_edge"
    if regime_key == "strong_bull":
        return "aggressive"
    if regime_key == "bull":
        return "selective"
    if regime_key == "neutral":
        return "selective"
    if regime_key == "bear":
        return "defensive"
    return "defensive"


def classify_regime(
    daily_trend_score: Optional[float],
    weekly_trend_score: Optional[float],
    breadth_score: Optional[float],
    sector_score: Optional[float],
    volatility_percentile: Optional[float] = None,
    volatility_label: Optional[str] = None,
) -> RegimeResult:
    raw = {
        "daily_trend": (daily_trend_score, "Daily index trend"),
        "weekly_trend": (weekly_trend_score, "Weekly index trend"),
        "breadth": (breadth_score, "Market breadth"),
        "sector_participation": (sector_score, "Sector participation"),
    }

    components: List[RegimeComponent] = []
    for key, (score, label) in raw.items():
        weight = REGIME_WEIGHTS[key]
        if score is None:
            components.append(
                RegimeComponent(key, label, None, weight, "No data available.", False)
            )
        else:
            clamped = max(-1.0, min(1.0, score))
            direction = "bullish" if clamped > 0.1 else "bearish" if clamped < -0.1 else "neutral"
            components.append(
                RegimeComponent(
                    key,
                    label,
                    round(clamped, 4),
                    weight,
                    f"Scores {clamped:+.2f} ({direction}), weighted {weight:.0%}.",
                )
            )

    usable = [c for c in components if c.available]
    confidence = round(sum(c.weight for c in usable), 4)

    limitations = [
        "Breadth covers the configured universe, not every listed stock.",
        "All inputs are end-of-day; nothing here reacts intraday.",
        "Thresholds are judgement-based and have not been validated against historical outcomes.",
    ]

    if not usable:
        return RegimeResult(
            classification="unavailable",
            label="Unavailable",
            score=None,
            confidence=0.0,
            components=components,
            posture="no_edge",
            posture_label=POSTURES["no_edge"][0],
            posture_detail=POSTURES["no_edge"][1],
            evidence=["No component had enough data to classify the market."],
            limitations=limitations,
        )

    total_weight = sum(c.weight for c in usable)
    score = sum(c.weight * (c.score or 0.0) for c in usable) / total_weight
    key, label = _band(score)

    evidence = [f"{c.label}: {c.detail}" for c in components]

    override = False
    if volatility_percentile is not None and volatility_percentile >= VOLATILITY_OVERRIDE_PERCENTILE:
        override = True
        key, label = "high_volatility", "High Volatility / Uncertain"
        evidence.append(
            f"Volatility is in the {volatility_percentile:.0f}th percentile of its own "
            f"one-year range, which overrides the directional reading. "
            f"High volatility is not a direction."
        )
    elif volatility_label:
        evidence.append(f"Volatility environment: {volatility_label}.")

    if confidence < 1.0:
        missing = [c.label for c in components if not c.available]
        evidence.append(
            f"Confidence {confidence:.0%}: no data for {', '.join(missing)}."
        )

    posture_key = _posture(key, override, confidence)
    posture_label, posture_detail = POSTURES[posture_key]

    return RegimeResult(
        classification=key,
        label=label,
        score=round(score, 4),
        confidence=confidence,
        components=components,
        posture=posture_key,
        posture_label=posture_label,
        posture_detail=posture_detail,
        volatility_override=override,
        evidence=evidence,
        limitations=limitations,
    )
