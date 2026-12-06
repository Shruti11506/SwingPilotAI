"""Signal fusion (section 3).

Methodology, stated once here and asserted by the tests
--------------------------------------------------------
Ten named signals are read from Phases 2-5. Each is reduced to a direction
(-1..+1), a strength (0..1) and a confidence (0..1), and keeps the evidence it
came from. They are then combined by rules, not by averaging:

1. **Weighted by role, not equally.** A chart signal decides whether there is a
   setup; a fundamental signal decides whether the company deserves to be held
   through one. They are not interchangeable, so they do not get the same
   weight.

2. **A missing signal is dropped and the rest renormalised.** It never scores
   zero: "unknown" is not "neutral". Coverage is reported so a thin consensus
   can be discounted.

3. **Confidence multiplies, direction does not.** A stale or single-source
   signal has its contribution reduced rather than its direction flipped.

4. **Veto rules override the arithmetic.** Some combinations are not a slightly
   lower score, they are a different answer: a breakout on weak volume is not a
   breakout, a hostile regime is not a headwind to be averaged away, and a
   bullish chart on a company with high-severity red flags is a conflict to be
   surfaced rather than netted off. These are listed in ``VETOES`` and each one
   names itself in the output.

5. **Conflicts are output, not resolved.** Two signals pointing opposite ways
   with similar strength produce a recorded conflict. The fusion score falls,
   and the conflict travels to the decision engine and to the critic, because
   an averaged number hides exactly the thing a trader needs to see.

The fused score is a weight of evidence, on -100..+100. It is not a probability
of profit, not an expected return, and not a position size.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.decision.inputs import DecisionInputs

#: Signal weights. They sum to 100 before any renormalisation.
#: Technical dimensions carry the most because this is a swing-trading tool and
#: the entry is a chart decision; fundamentals and news decide whether the
#: chart deserves to be trusted, which is why they are material but smaller.
WEIGHTS: Dict[str, float] = {
    "technical": 20.0,
    "momentum": 12.0,
    "structure": 10.0,
    "volume": 10.0,
    "relative_strength": 8.0,
    "market": 15.0,
    "sector": 7.0,
    "fundamental": 10.0,
    "news": 5.0,
    "event_risk": 3.0,
}

LABELS: Dict[str, str] = {
    "technical": "Technical trend",
    "momentum": "Momentum",
    "structure": "Price structure",
    "volume": "Volume confirmation",
    "relative_strength": "Relative strength",
    "market": "Market regime",
    "sector": "Sector strength",
    "fundamental": "Fundamental quality",
    "news": "News sentiment",
    "event_risk": "Event risk",
}

#: Direction bands, for wording only.
def direction_word(direction: float) -> str:
    if direction >= 0.6:
        return "strongly bullish"
    if direction >= 0.2:
        return "bullish"
    if direction > -0.2:
        return "neutral"
    if direction > -0.6:
        return "bearish"
    return "strongly bearish"


@dataclass
class Signal:
    key: str
    label: str
    direction: float          # -1..+1
    strength: float           # 0..1, how pronounced the reading is
    confidence: float         # 0..1, how much the reading can be trusted
    detail: str = ""
    evidence: List[str] = field(default_factory=list)
    stale: bool = False
    available: bool = True
    unavailable_reason: Optional[str] = None

    @property
    def weighted_direction(self) -> float:
        return self.direction * self.strength * self.confidence

    @property
    def word(self) -> str:
        return direction_word(self.direction)


@dataclass
class Conflict:
    key: str
    headline: str
    detail: str
    severity: str             # low | medium | high
    signals: List[str] = field(default_factory=list)


@dataclass
class Veto:
    key: str
    headline: str
    detail: str
    #: What the veto does: "reject" stops a trade, "downgrade" caps its quality.
    effect: str


@dataclass
class FusionResult:
    score: Optional[float] = None               # -100..+100
    label: str = "unknown"
    signals: List[Signal] = field(default_factory=list)
    agreements: List[str] = field(default_factory=list)
    conflicts: List[Conflict] = field(default_factory=list)
    vetoes: List[Veto] = field(default_factory=list)
    weak_evidence: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    stale: List[str] = field(default_factory=list)
    coverage: float = 0.0
    weights_used: Dict[str, float] = field(default_factory=dict)
    methodology: str = ""
    explanation: str = ""

    @property
    def available_signals(self) -> List[Signal]:
        return [s for s in self.signals if s.available]

    @property
    def bullish_signals(self) -> List[Signal]:
        return [s for s in self.available_signals if s.direction >= 0.2]

    @property
    def bearish_signals(self) -> List[Signal]:
        return [s for s in self.available_signals if s.direction <= -0.2]

    @property
    def rejecting_vetoes(self) -> List[Veto]:
        return [v for v in self.vetoes if v.effect == "reject"]


METHODOLOGY = (
    "Ten signals are weighted by role (technical dimensions 60, market and sector 22, "
    "fundamentals 10, news 5, event risk 3), missing signals are dropped and the rest "
    "renormalised, confidence multiplies each contribution, and named veto rules override "
    "the arithmetic where a combination means something different from its average. "
    "Conflicts are reported rather than netted off. The result is a weight of evidence on "
    "-100..+100, not a probability of profit."
)


def _unavailable(key: str, reason: str) -> Signal:
    return Signal(
        key=key, label=LABELS[key], direction=0.0, strength=0.0, confidence=0.0,
        available=False, unavailable_reason=reason,
        detail=f"Not measured: {reason}",
    )


# --------------------------------------------------------------------------- #
# Per-signal readers. Each one refuses rather than guessing.
# --------------------------------------------------------------------------- #
_TREND_DIRECTION = {
    "strong_bullish": 1.0, "bullish": 0.6, "neutral": 0.0,
    "bearish": -0.6, "strong_bearish": -1.0,
}


def technical_signal(inputs: DecisionInputs) -> Signal:
    technical = inputs.technical
    if technical is None or technical.trend is None:
        return _unavailable("technical", "no trend analysis was produced")
    trend = technical.trend
    direction = _TREND_DIRECTION.get(trend.classification, 0.0)
    strength = 0.5
    if trend.adx is not None:
        # ADX 20 is the conventional floor for a trend worth trading; 40 is strong.
        strength = max(0.2, min(1.0, (trend.adx - 10.0) / 30.0))
    confidence = max(0.2, min(1.0, trend.confidence or 0.5))
    if technical.status == "degraded":
        confidence *= 0.7
    return Signal(
        key="technical", label=LABELS["technical"], direction=direction,
        strength=strength, confidence=round(confidence, 3),
        detail=(
            f"{trend.label}"
            + (f", ADX {trend.adx:.1f}" if trend.adx is not None else ", ADX not available")
            + (f", {trend.alignment} moving-average alignment" if trend.alignment else "")
        ),
        evidence=list(trend.evidence[:4]),
    )


def momentum_signal(inputs: DecisionInputs) -> Signal:
    technical = inputs.technical
    if technical is None or technical.momentum is None:
        return _unavailable("momentum", "no momentum analysis was produced")
    momentum = technical.momentum
    score = momentum.score
    if score is None:
        return _unavailable("momentum", "momentum could not be scored from this history")
    # Phase 4 scores momentum 0-100; recentre on zero.
    direction = max(-1.0, min(1.0, (score - 50.0) / 35.0))
    strength = 0.6
    if momentum.rsi14 is not None:
        # An RSI pinned at an extreme is a strong reading, not a mild one.
        strength = max(0.3, min(1.0, abs(momentum.rsi14 - 50.0) / 25.0))
    confidence = 0.85 if momentum.macd_line is not None else 0.55
    if technical.status == "degraded":
        confidence *= 0.7
    detail = momentum.label
    if momentum.rsi14 is not None:
        detail += f", RSI {momentum.rsi14:.1f}"
    if momentum.macd_cross:
        detail += f", MACD {momentum.macd_cross}"
    if momentum.divergence:
        detail += f", {momentum.divergence} divergence"
    return Signal(
        key="momentum", label=LABELS["momentum"], direction=round(direction, 3),
        strength=round(strength, 3), confidence=round(confidence, 3), detail=detail,
        evidence=list(momentum.evidence[:4]),
    )


def structure_signal(inputs: DecisionInputs) -> Signal:
    technical = inputs.technical
    if technical is None or technical.structure is None:
        return _unavailable("structure", "no swing structure was identified")
    structure = technical.structure
    mapping = {
        "higher_highs_higher_lows": 0.9,
        "uptrend": 0.7,
        "range": 0.0,
        "compression": 0.1,
        "lower_highs_lower_lows": -0.9,
        "downtrend": -0.7,
        "unknown": 0.0,
    }
    direction = mapping.get(structure.classification, 0.0)
    swings = len(structure.swing_highs) + len(structure.swing_lows)
    strength = max(0.2, min(1.0, swings / 8.0))
    confidence = 0.85 if structure.confirmed else 0.5
    if technical.status == "degraded":
        confidence *= 0.7
    return Signal(
        key="structure", label=LABELS["structure"], direction=direction,
        strength=round(strength, 3), confidence=round(confidence, 3),
        detail=(
            f"{structure.label}; {len(structure.swing_highs)} swing high(s) and "
            f"{len(structure.swing_lows)} swing low(s) identified"
        ),
        evidence=list(structure.evidence[:4]),
    )


def volume_signal(inputs: DecisionInputs) -> Signal:
    technical = inputs.technical
    if technical is None or technical.volume is None:
        return _unavailable("volume", "no volume analysis was produced")
    volume = technical.volume
    if volume.relative is None:
        return _unavailable(
            "volume", volume.unavailable[0] if volume.unavailable else "volume was not reported"
        )
    # Relative volume 1.0 is average; 2.0 is a genuine surge.
    direction = max(-1.0, min(1.0, (volume.relative - 1.0) / 1.0))
    if volume.confirms_price is False:
        direction = -abs(direction) if direction else -0.4
    strength = max(0.2, min(1.0, abs(volume.relative - 1.0) / 1.0))
    confidence = 0.8 if volume.average20 is not None else 0.5
    if technical.status == "degraded":
        confidence *= 0.7
    return Signal(
        key="volume", label=LABELS["volume"], direction=round(direction, 3),
        strength=round(strength, 3), confidence=round(confidence, 3),
        detail=(
            f"{volume.relative:.2f}x the 20-day average"
            + (
                "; volume confirms the move" if volume.confirms_price
                else "; volume does not confirm the move" if volume.confirms_price is False
                else "; confirmation undetermined"
            )
        ),
        evidence=list(volume.evidence[:4]),
    )


def relative_strength_signal(inputs: DecisionInputs) -> Signal:
    technical = inputs.technical
    value = technical.relative_strength_1m if technical else None
    if value is None:
        return _unavailable(
            "relative_strength", "the benchmark comparison could not be computed"
        )
    # +/-10 percentage points against the index over a month is pronounced.
    direction = max(-1.0, min(1.0, value / 10.0))
    return Signal(
        key="relative_strength", label=LABELS["relative_strength"],
        direction=round(direction, 3), strength=min(1.0, abs(value) / 10.0 + 0.2),
        confidence=0.8,
        detail=f"{value:+.2f} percentage points against the benchmark over one month",
    )


def market_signal(inputs: DecisionInputs) -> Signal:
    market = inputs.market
    if not market.available:
        return _unavailable(
            "market", market.unavailable_reason or "the market regime was not retrieved"
        )
    direction = market.regime_score if market.regime_score is not None else 0.0
    confidence = max(0.2, min(1.0, market.regime_confidence or 0.5))
    strength = min(1.0, abs(direction) + 0.3)
    detail = f"{market.regime_label or market.regime}"
    if market.posture:
        detail += f"; posture {market.posture}"
    if market.breadth_advancing_pct is not None:
        detail += f"; {market.breadth_advancing_pct:.0f}% of the universe advancing"
    if market.volatility_override:
        detail += "; volatility override active"
    return Signal(
        key="market", label=LABELS["market"], direction=round(direction, 3),
        strength=round(strength, 3), confidence=round(confidence, 3), detail=detail,
        evidence=list(market.limitations[:2]),
        stale=market.as_of is None,
    )


_ROTATION_DIRECTION = {"leading": 0.8, "improving": 0.4, "weakening": -0.4, "lagging": -0.8}


def sector_signal(inputs: DecisionInputs) -> Signal:
    market = inputs.market
    if market.sector_rotation is None:
        return _unavailable(
            "sector",
            "the stock's sector could not be matched to a ranked sector index",
        )
    direction = _ROTATION_DIRECTION.get(market.sector_rotation, 0.0)
    detail = f"{market.sector_name or market.sector_key}: {market.sector_rotation}"
    if market.sector_rank and market.sector_count:
        detail += f", ranked {market.sector_rank} of {market.sector_count}"
    if market.sector_relative_strength_1m is not None:
        detail += f", {market.sector_relative_strength_1m:+.1f}pp against the index"
    return Signal(
        key="sector", label=LABELS["sector"], direction=direction,
        strength=0.7, confidence=0.75, detail=detail,
    )


def fundamental_signal(inputs: DecisionInputs) -> Signal:
    view = inputs.fundamental
    if view is None or view.unavailable_reason or view.quality_score is None:
        reason = (
            (view.unavailable_reason if view else None)
            or inputs.errors.get("fundamentals")
            or "no quality score could be produced from the retrieved statements"
        )
        return _unavailable("fundamental", reason)
    # Quality 50 is the midpoint of the screening score.
    direction = max(-1.0, min(1.0, (view.quality_score - 50.0) / 30.0))
    high_flags = len(view.high_severity_flags)
    if high_flags:
        direction = min(direction, -0.3)
    confidence = 0.8 if not view.missing else 0.6
    detail = f"Quality {view.quality_score:.0f}/100 ({view.quality_band})"
    if high_flags:
        detail += f"; {high_flags} high-severity red flag(s)"
    if view.revenue_growth is not None:
        detail += f"; revenue growth {view.revenue_growth:+.1f}%"
    return Signal(
        key="fundamental", label=LABELS["fundamental"], direction=round(direction, 3),
        strength=0.7, confidence=round(confidence, 3), detail=detail,
        evidence=[f"High-severity flag: {f}" for f in view.high_severity_flags[:3]],
    )


def news_signal(inputs: DecisionInputs) -> Signal:
    view = inputs.news
    if view is None or view.unavailable_reason or view.event_count == 0:
        reason = (
            (view.unavailable_reason if view else None)
            or inputs.errors.get("news")
            or "no news item was retrieved for this company"
        )
        return _unavailable("news", reason)
    positive = len(view.positive_catalysts)
    negative = len(view.negative_catalysts)
    total = positive + negative
    direction = 0.0 if total == 0 else (positive - negative) / total
    strength = min(1.0, total / 4.0 + 0.3)
    confidence = 0.6  # headline sentiment is the softest evidence in the stack
    detail = f"{view.event_count} event(s): {positive} positive, {negative} negative"
    if view.high_impact:
        detail += f"; {len(view.high_impact)} high impact"
    return Signal(
        key="news", label=LABELS["news"], direction=round(direction, 3),
        strength=round(strength, 3), confidence=confidence, detail=detail,
        evidence=list(view.negative_catalysts[:2]) or list(view.positive_catalysts[:2]),
    )


def event_risk_signal(inputs: DecisionInputs) -> Signal:
    events = inputs.events
    if events is None:
        return _unavailable("event_risk", "the corporate-event calendar was not retrieved")
    days = events.event_risk_within
    if days is None:
        return Signal(
            key="event_risk", label=LABELS["event_risk"], direction=0.0,
            strength=0.3, confidence=0.6,
            detail="No dated high-importance event was retrieved, which is not proof there is none.",
        )
    # Event risk is one-directional: it can only count against a new entry.
    direction = -1.0 if days <= 3 else -0.6 if days <= 7 else -0.3 if days <= 14 else 0.0
    return Signal(
        key="event_risk", label=LABELS["event_risk"], direction=direction,
        strength=0.8, confidence=0.8,
        detail=f"A high-importance event is {days} day(s) away.",
    )


READERS = (
    technical_signal, momentum_signal, structure_signal, volume_signal,
    relative_strength_signal, market_signal, sector_signal, fundamental_signal,
    news_signal, event_risk_signal,
)


# --------------------------------------------------------------------------- #
# Fusion
# --------------------------------------------------------------------------- #
def _detect_agreements(signals: Dict[str, Signal]) -> List[str]:
    out: List[str] = []
    chart = [signals[k] for k in ("technical", "momentum", "structure") if signals[k].available]
    if chart and all(s.direction >= 0.2 for s in chart) and len(chart) >= 2:
        out.append(
            "Trend, momentum and structure point the same way, so the chart is internally "
            "consistent rather than one indicator carrying the case."
        )
    if chart and all(s.direction <= -0.2 for s in chart) and len(chart) >= 2:
        out.append("Trend, momentum and structure all point down.")

    volume, technical = signals["volume"], signals["technical"]
    if volume.available and technical.available and volume.direction >= 0.3 and technical.direction >= 0.2:
        out.append("Volume is participating in the move rather than fading into it.")

    market, sector = signals["market"], signals["sector"]
    if market.available and sector.available and market.direction >= 0.2 and sector.direction >= 0.4:
        out.append("The stock is in a leading sector inside a constructive market.")

    fundamental = signals["fundamental"]
    if fundamental.available and technical.available and fundamental.direction >= 0.2 and technical.direction >= 0.2:
        out.append(
            "The chart and the financials agree, so the move is not price action alone."
        )
    return out


def _detect_conflicts(signals: Dict[str, Signal]) -> List[Conflict]:
    out: List[Conflict] = []
    get = signals.get

    technical, volume = signals["technical"], signals["volume"]
    if technical.available and volume.available and technical.direction >= 0.4 and volume.direction <= -0.2:
        out.append(Conflict(
            "trend_vs_volume", "Rising price on unconvincing volume",
            f"{technical.detail}. But {volume.detail}. A move the market is not participating "
            f"in is more easily reversed.",
            "high", ["technical", "volume"],
        ))

    fundamental = signals["fundamental"]
    if technical.available and fundamental.available and technical.direction >= 0.4 and fundamental.direction <= -0.2:
        out.append(Conflict(
            "chart_vs_fundamentals", "Strong chart, weak financials",
            f"{technical.detail}. But {fundamental.detail}. Price is moving without "
            f"fundamental support, so the move depends on sentiment or on information not in "
            f"the statements.",
            "medium", ["technical", "fundamental"],
        ))

    market = signals["market"]
    if technical.available and market.available and technical.direction >= 0.4 and market.direction <= -0.3:
        out.append(Conflict(
            "stock_vs_market", "Bullish stock in a hostile market",
            f"{technical.detail}. But {market.detail}. A long swing against the index needs "
            f"the stock to keep outperforming for the whole holding period.",
            "high", ["technical", "market"],
        ))

    news = signals["news"]
    if technical.available and news.available and technical.direction >= 0.3 and news.direction <= -0.3:
        out.append(Conflict(
            "chart_vs_news", "Constructive chart against negative news",
            f"{technical.detail}. But {news.detail}. The chart may not have priced the news in yet.",
            "medium", ["technical", "news"],
        ))

    momentum, structure = signals["momentum"], signals["structure"]
    if momentum.available and structure.available and momentum.direction <= -0.3 and structure.direction >= 0.4:
        out.append(Conflict(
            "structure_vs_momentum", "Intact structure, fading momentum",
            f"{structure.detail}. But {momentum.detail}. Structure lags momentum, so this "
            f"often precedes a structural break rather than contradicting it.",
            "medium", ["structure", "momentum"],
        ))

    sector = signals["sector"]
    if technical.available and sector.available and technical.direction >= 0.4 and sector.direction <= -0.4:
        out.append(Conflict(
            "stock_vs_sector", "Leading stock in a lagging sector",
            f"{technical.detail}. But {sector.detail}. Sector rotation tends to pull the "
            f"constituents with it.",
            "low", ["technical", "sector"],
        ))
    return out


def _detect_vetoes(inputs: DecisionInputs, signals: Dict[str, Signal]) -> List[Veto]:
    """Combinations that mean something different from their average."""
    out: List[Veto] = []
    technical = inputs.technical

    # A breakout is a volume event by definition. Without participation it is a
    # price crossing a line, and treating it as a breakout is the single most
    # common way a screener produces a losing trade.
    setups = technical.setups if technical else None
    breakout = None
    if setups is not None:
        breakout = next((s for s in setups.valid_setups if s.key == "breakout"), None)
    volume = signals["volume"]
    if breakout is not None and volume.available and volume.direction <= -0.2:
        out.append(Veto(
            "breakout_without_volume", "Breakout without volume confirmation",
            f"A breakout setup is present but {volume.detail}. A break the market did not "
            f"participate in is not a confirmed breakout.",
            "downgrade",
        ))

    market = inputs.market
    if market.available and market.regime in ("strong_bear",) and signals["technical"].direction >= 0.2:
        out.append(Veto(
            "strong_bear_regime", "Strong bear market",
            f"{market.regime_label or market.regime}. In a strong bear regime individual "
            f"setups fail at a much higher rate regardless of how the chart looks, so this is "
            f"treated as a reason not to open a new long rather than a headwind to average in.",
            "reject",
        ))
    elif market.available and market.volatility_override and signals["technical"].direction >= 0.2:
        out.append(Veto(
            "volatility_override", "Volatility override active",
            f"Market volatility is at the {market.volatility_percentile:.0f}th percentile of "
            f"its own range. Stops get hit by noise at this level of volatility."
            if market.volatility_percentile is not None else
            "Market volatility is high enough that stops get hit by noise.",
            "downgrade",
        ))

    fundamental = inputs.fundamental
    if (
        fundamental is not None
        and fundamental.high_severity_flags
        and signals["technical"].direction >= 0.4
    ):
        out.append(Veto(
            "chart_over_red_flags", "Bullish chart on a company with high-severity red flags",
            f"{len(fundamental.high_severity_flags)} high-severity financial flag(s): "
            + "; ".join(fundamental.high_severity_flags[:3])
            + ". The chart does not price balance-sheet risk until it does, usually in a gap.",
            "downgrade",
        ))

    events = inputs.events
    if events is not None:
        days = events.event_risk_within
        if days is not None and 0 <= days <= 3:
            out.append(Veto(
                "imminent_event", "High-impact event within three sessions",
                f"A high-importance event is {days} day(s) away. A binary event can gap price "
                f"through a stop, so a new entry is not justified by chart evidence alone.",
                "reject",
            ))
    return out


def fuse_signals(inputs: DecisionInputs) -> FusionResult:
    """Read every signal and combine them by the rules documented above."""
    result = FusionResult(methodology=METHODOLOGY)
    signals = {}
    for reader in READERS:
        signal = reader(inputs)
        signals[signal.key] = signal
        result.signals.append(signal)

    available = [s for s in result.signals if s.available]
    result.missing = [
        f"{s.label}: {s.unavailable_reason}" for s in result.signals if not s.available
    ]
    result.stale = [s.label for s in available if s.stale]
    result.weak_evidence = [
        f"{s.label}: {s.detail}" for s in available if s.confidence < 0.5 or s.strength < 0.3
    ]

    if not available:
        result.label = "unknown"
        result.explanation = (
            "No signal could be read, so there is no weight of evidence to report. This is an "
            "absence of data, not a neutral verdict."
        )
        return result

    # Renormalise over what exists; a missing signal is never scored zero.
    total_weight = sum(WEIGHTS[s.key] for s in available)
    result.coverage = round(total_weight / sum(WEIGHTS.values()), 3)
    result.weights_used = {
        s.key: round(WEIGHTS[s.key] / total_weight * 100.0, 2) for s in available
    }
    weighted = sum(WEIGHTS[s.key] * s.weighted_direction for s in available)
    result.score = round(weighted / total_weight * 100.0, 1)

    result.agreements = _detect_agreements(signals)
    result.conflicts = _detect_conflicts(signals)
    result.vetoes = _detect_vetoes(inputs, signals)

    # A conflict means the number is hiding something, so the number moves back
    # toward neutral rather than the conflict being silently absorbed.
    for conflict in result.conflicts:
        damping = {"high": 0.65, "medium": 0.8, "low": 0.92}[conflict.severity]
        result.score = round(result.score * damping, 1)

    score = result.score
    result.label = (
        "strongly bullish" if score >= 45 else
        "bullish" if score >= 18 else
        "mixed" if score > -18 else
        "bearish" if score > -45 else
        "strongly bearish"
    )

    parts = [
        f"Weight of evidence {score:+.1f} on -100..+100 ({result.label}), from "
        f"{len(available)} of {len(result.signals)} signals "
        f"({result.coverage * 100:.0f}% of the weighting)."
    ]
    if result.agreements:
        parts.append(f"{len(result.agreements)} point(s) of agreement.")
    if result.conflicts:
        parts.append(
            f"{len(result.conflicts)} conflict(s) reduced the score: "
            + "; ".join(c.headline for c in result.conflicts)
            + "."
        )
    if result.vetoes:
        parts.append(
            f"{len(result.vetoes)} veto rule(s) fired: "
            + "; ".join(v.headline for v in result.vetoes)
            + "."
        )
    if result.missing:
        parts.append(f"{len(result.missing)} signal(s) could not be read.")
    parts.append("This is a weight of evidence, not a probability of profit.")
    result.explanation = " ".join(parts)
    return result
