"""Swing setup detection (section 12).

Deterministic rules only. The engine is expected to conclude NO VALID SETUP
often: forcing a setup onto every stock is how a screener becomes useless.

A breakout is never "confirmed" because price merely crossed a level intraday —
confirmation requires a close beyond the zone plus volume participation.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.technical.momentum import MomentumResult
from app.technical.sr import LevelsResult
from app.technical.structure import StructureResult
from app.technical.trend import TrendResult
from app.technical.volatility import VolatilityResult
from app.technical.volume import VolumeResult

#: A close this far beyond the zone counts as a break rather than a wick.
BREAK_MARGIN_PCT = 0.3
#: Volume multiple a convincing break usually carries.
BREAKOUT_VOLUME_X = 1.5
#: Beyond this above the breakout zone, an entry is chasing.
EXTENDED_PCT = 6.0
PULLBACK_MIN_PCT = 2.0
PULLBACK_MAX_PCT = 12.0


@dataclass
class Setup:
    key: str
    name: str
    status: str
    status_label: str
    valid: bool
    confidence: str                     # high | medium | low
    evidence: List[str] = field(default_factory=list)
    concerns: List[str] = field(default_factory=list)
    conditions_to_confirm: List[str] = field(default_factory=list)
    invalidation: Optional[str] = None


@dataclass
class SetupScan:
    setups: List[Setup] = field(default_factory=list)
    valid_setups: List[Setup] = field(default_factory=list)
    conclusion: str = "NO VALID SETUP"
    reasons_no_setup: List[str] = field(default_factory=list)


@dataclass
class AnalysisBundle:
    """Everything the setup rules read. Assembled once by the service."""

    price: float
    trend: TrendResult
    momentum: MomentumResult
    volume: VolumeResult
    structure: StructureResult
    levels: LevelsResult
    volatility: VolatilityResult
    relative_strength_1m: Optional[float] = None
    data_degraded: bool = False


# --- A. Breakout -------------------------------------------------------------
def evaluate_breakout(b: AnalysisBundle) -> Setup:
    setup = Setup("breakout", "Breakout", "no_setup", "No breakout setup", False, "low")
    zone = b.levels.nearest_resistance
    price = b.price

    if zone is None:
        if b.structure.recent_breakout and b.levels.recent_high:
            setup.status, setup.status_label = "breakout_detected", "Breakout detected"
            setup.evidence.append(
                f"No overhead resistance remains: price has cleared the recent high of "
                f"{b.levels.recent_high:,.2f}."
            )
        else:
            setup.concerns.append("No resistance zone was identified to break.")
            return setup
    else:
        distance = (zone.mid - price) / price * 100.0
        beyond = (price - zone.upper) / zone.upper * 100.0

        if price < zone.lower:
            if distance <= 4.0:
                setup.status, setup.status_label = "approaching", "Approaching resistance"
                setup.evidence.append(
                    f"Price is {distance:.2f}% below the resistance zone "
                    f"{zone.lower:,.2f}-{zone.upper:,.2f} ({zone.touches} touches)."
                )
                setup.conditions_to_confirm.append(
                    f"A daily close above {zone.upper:,.2f} on at least "
                    f"{BREAKOUT_VOLUME_X}x average volume."
                )
            else:
                setup.concerns.append(
                    f"Resistance is {distance:.2f}% away: too far for a breakout setup."
                )
                return setup
        elif beyond < BREAK_MARGIN_PCT:
            setup.status, setup.status_label = "developing", "Developing"
            setup.evidence.append(
                f"Price is inside the resistance zone {zone.lower:,.2f}-{zone.upper:,.2f}."
            )
            setup.conditions_to_confirm.append(
                f"A decisive close above {zone.upper:,.2f} (more than {BREAK_MARGIN_PCT}% beyond)."
            )
        else:
            volume_ok = b.volume.relative is not None and b.volume.relative >= BREAKOUT_VOLUME_X
            if volume_ok:
                setup.status, setup.status_label = "confirmed", "Breakout confirmed"
                setup.evidence.append(
                    f"Closed {beyond:.2f}% above the zone on {b.volume.relative:.2f}x average volume."
                )
            else:
                setup.status, setup.status_label = "breakout_detected", "Breakout detected, unconfirmed"
                setup.evidence.append(f"Closed {beyond:.2f}% above the resistance zone.")
                setup.concerns.append(
                    f"Volume is {b.volume.relative if b.volume.relative is not None else 'unknown'}"
                    f"x average, below the {BREAKOUT_VOLUME_X}x a convincing break usually carries. "
                    f"A break without volume fails more often."
                )
                setup.conditions_to_confirm.append(
                    "A follow-through close that holds above the zone on higher volume."
                )
            if beyond > EXTENDED_PCT:
                setup.status, setup.status_label = "extended", "Extended beyond entry"
                setup.concerns.append(
                    f"Price is {beyond:.2f}% beyond the zone: entering here is chasing, and the "
                    f"stop would have to sit far below."
                )
        setup.invalidation = f"A close back below {zone.lower:,.2f} voids the breakout."

    # --- context that can disqualify a technically-valid break --------------
    if b.trend.classification in ("bearish", "strong_bearish"):
        setup.concerns.append(f"Trend reads {b.trend.label}: breakouts against the trend fail more often.")
    if b.trend.trend_strength == "weak":
        setup.concerns.append(f"ADX {b.trend.adx}: there is no strong trend to carry the break.")
    if b.momentum.divergence == "bearish":
        setup.concerns.append("Bearish momentum divergence against the breakout.")
    if b.volatility.classification in ("high", "extreme"):
        setup.concerns.append(
            f"{b.volatility.label} volatility: stops must be wide, which worsens risk/reward."
        )
    if b.relative_strength_1m is not None and b.relative_strength_1m < 0:
        setup.concerns.append(
            f"Underperforming the index by {abs(b.relative_strength_1m):.2f}% over a month."
        )

    setup.valid = setup.status in ("approaching", "developing", "breakout_detected", "confirmed")
    if setup.status == "extended":
        setup.valid = False
    setup.confidence = _confidence(setup)
    return setup


# --- B. Pullback -------------------------------------------------------------
def evaluate_pullback(b: AnalysisBundle) -> Setup:
    setup = Setup("pullback", "Pullback", "no_setup", "No pullback setup", False, "low")

    if b.trend.classification not in ("bullish", "strong_bullish"):
        setup.concerns.append(
            f"A pullback setup needs an established uptrend; trend reads {b.trend.label}."
        )
        return setup

    depth = b.structure.pullback_pct
    if depth is None:
        setup.concerns.append("Pullback depth could not be measured.")
        return setup

    if depth > -PULLBACK_MIN_PCT:
        setup.status, setup.status_label = "healthy_trend", "Healthy trend, no pullback yet"
        setup.evidence.append(f"Price is {depth:.2f}% from its recent high: no meaningful pullback.")
        setup.conditions_to_confirm.append(
            f"A pullback of {PULLBACK_MIN_PCT}-{PULLBACK_MAX_PCT}% that holds structure."
        )
        setup.valid = False
        setup.confidence = _confidence(setup)
        return setup

    if depth < -PULLBACK_MAX_PCT:
        setup.status, setup.status_label = "trend_damaged", "Trend damaged"
        setup.concerns.append(
            f"Price is {depth:.2f}% off its recent high, deeper than the "
            f"{PULLBACK_MAX_PCT}% a normal pullback holds."
        )
        return setup

    setup.evidence.append(f"Price has pulled back {depth:.2f}% from its recent high.")

    ema50 = b.trend.emas.get("ema50")
    holding = ema50 is not None and b.price > ema50
    if ema50 is not None:
        (setup.evidence if holding else setup.concerns).append(
            f"Price is {'above' if holding else 'below'} EMA50 ({ema50:,.2f})."
        )
    if b.structure.classification == "uptrend":
        setup.evidence.append("Higher-high / higher-low structure is still intact.")
    elif b.structure.recent_breakdown:
        setup.concerns.append("Structure broke its recent range low during the pullback.")

    recovering = b.momentum.classification in ("positive", "strong_positive") or \
        b.momentum.macd_cross == "bullish"
    if recovering:
        setup.status, setup.status_label = "potential_entry", "Potential pullback entry"
        setup.evidence.append("Momentum is turning back up while the pullback holds.")
    else:
        setup.status, setup.status_label = "confirmation_pending", "Confirmation pending"
        setup.conditions_to_confirm.append(
            "A candle that closes higher with momentum turning up, confirming the pullback is over."
        )

    if not holding and ema50 is not None:
        setup.status, setup.status_label = "trend_damaged", "Trend damaged"

    support = b.levels.nearest_support
    if support:
        setup.evidence.append(
            f"Support {support.lower:,.2f}-{support.upper:,.2f} sits "
            f"{abs(support.distance_pct or 0):.2f}% below."
        )
        setup.invalidation = f"A close below {support.lower:,.2f} voids the setup."
    elif ema50:
        setup.invalidation = f"A close below EMA50 ({ema50:,.2f}) voids the setup."

    if b.volume.divergence == "bearish":
        setup.concerns.append("Volume has been thinning as price advanced.")

    setup.valid = setup.status in ("potential_entry", "confirmation_pending")
    setup.confidence = _confidence(setup)
    return setup


# --- C. Trend continuation ----------------------------------------------------
def evaluate_continuation(b: AnalysisBundle) -> Setup:
    setup = Setup("continuation", "Trend continuation", "no_setup", "No continuation setup", False, "low")

    if b.trend.classification not in ("bullish", "strong_bullish"):
        setup.concerns.append(f"Trend reads {b.trend.label}; there is no trend to continue.")
        return setup
    if b.structure.classification != "uptrend":
        setup.concerns.append(
            f"Structure reads {b.structure.label}, so continuation is not established."
        )
        return setup

    setup.evidence.append(f"{b.trend.label} trend with {b.structure.label.lower()}.")
    if b.trend.consistency_pct is not None:
        setup.evidence.append(
            f"{b.trend.consistency_pct:.0f}% of recent candles closed above EMA20."
        )
    if b.trend.adx is not None:
        (setup.evidence if b.trend.adx >= 25 else setup.concerns).append(
            f"ADX {b.trend.adx:.1f} indicates a {b.trend.trend_strength} trend."
        )
    if b.momentum.classification in ("positive", "strong_positive"):
        setup.evidence.append(f"Momentum is {b.momentum.label.lower()}.")
    else:
        setup.concerns.append(f"Momentum reads {b.momentum.label.lower()}.")
    if b.volume.trend == "rising":
        setup.evidence.append("Average volume is rising.")

    if b.trend.deterioration:
        setup.status, setup.status_label = "deteriorating", "Trend deteriorating"
        setup.concerns.extend(b.trend.deterioration)
    elif b.momentum.classification in ("positive", "strong_positive"):
        setup.status, setup.status_label = "active", "Continuation active"
        setup.valid = True
    else:
        setup.status, setup.status_label = "pending", "Continuation pending momentum"
        setup.conditions_to_confirm.append("Momentum turning positive again.")

    ema20 = b.trend.emas.get("ema20")
    if ema20:
        setup.invalidation = f"A sustained close below EMA20 ({ema20:,.2f}) ends the continuation."
    setup.confidence = _confidence(setup)
    return setup


# --- D. Consolidation ---------------------------------------------------------
def evaluate_consolidation(b: AnalysisBundle) -> Setup:
    setup = Setup("consolidation", "Consolidation", "no_setup", "No consolidation", False, "low")

    compressing = bool(b.structure.compression)
    ranging = b.structure.classification == "range"
    contracting = b.volatility.range_state == "contracting"

    if not (compressing or ranging or contracting):
        setup.concerns.append("Price is not compressing or ranging.")
        return setup

    setup.status, setup.status_label = "consolidating", "Consolidating"
    setup.valid = True
    if compressing:
        setup.evidence.append("Bollinger bandwidth is near the bottom of its recent range.")
    if ranging:
        setup.evidence.append("Structure shows higher lows against lower highs.")
    if contracting:
        setup.evidence.append("ATR is contracting against its own baseline.")
    if b.structure.range_high and b.structure.range_low:
        setup.evidence.append(
            f"Range boundaries roughly {b.structure.range_low:,.2f} to {b.structure.range_high:,.2f}."
        )
        setup.invalidation = (
            f"A decisive close outside {b.structure.range_low:,.2f}-"
            f"{b.structure.range_high:,.2f} resolves the range."
        )
    setup.concerns.append(
        "The direction a consolidation resolves in is not knowable in advance; this is a "
        "watch condition, not a directional setup."
    )
    setup.conditions_to_confirm.append(
        "A close outside the range on expanding volume, in either direction."
    )
    setup.confidence = _confidence(setup)
    return setup


def _confidence(setup: Setup) -> str:
    if not setup.valid:
        return "low"
    if len(setup.concerns) == 0 and len(setup.evidence) >= 3:
        return "high"
    if len(setup.concerns) <= 1:
        return "medium"
    return "low"


def detect_setups(b: AnalysisBundle) -> SetupScan:
    scan = SetupScan()
    scan.setups = [
        evaluate_breakout(b),
        evaluate_pullback(b),
        evaluate_continuation(b),
        evaluate_consolidation(b),
    ]
    scan.valid_setups = [s for s in scan.setups if s.valid]

    if b.data_degraded:
        scan.reasons_no_setup.append(
            "Data quality is degraded, so no setup is treated as actionable."
        )
        scan.valid_setups = []

    if scan.valid_setups:
        best = max(scan.valid_setups, key=lambda s: {"high": 3, "medium": 2, "low": 1}[s.confidence])
        scan.conclusion = f"{best.name}: {best.status_label}"
    else:
        scan.conclusion = "NO VALID SETUP"
        for setup in scan.setups:
            if setup.concerns:
                scan.reasons_no_setup.append(f"{setup.name}: {setup.concerns[0]}")
    return scan
