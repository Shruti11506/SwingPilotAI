"""Trade setup classification (section 4).

Phase 4 answers "is there a breakout, pullback, continuation or consolidation
here?". This module answers the sharper question a trade plan needs: *which*
named setup is this, and *where in its life* is it - still forming, approaching
its trigger, triggered, confirmed, or already failed.

Two rules hold throughout:

  * A setup is never forced. Eleven patterns are tested and a stock is allowed
    to match none of them; "no setup" is a real and common answer.
  * The status is read from evidence, not from optimism. A price that has
    crossed a level intraday is TRIGGERED, not CONFIRMED - confirmation needs a
    close beyond the zone with volume participation.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.decision.inputs import DecisionInputs

#: Setup lifecycle. Ordered from earliest to latest, then the failure states.
STATUSES = (
    "FORMING",
    "DEVELOPING",
    "APPROACHING_TRIGGER",
    "TRIGGERED",
    "CONFIRMED",
    "FAILED",
    "INVALIDATED",
    "EXPIRED",
)

#: Statuses from which an entry may be considered at all.
ACTIONABLE_STATUSES = ("TRIGGERED", "CONFIRMED")
#: Statuses that mean the setup is over.
DEAD_STATUSES = ("FAILED", "INVALIDATED", "EXPIRED")

STATUS_MEANING: Dict[str, str] = {
    "FORMING": "The pattern is only beginning to appear; most of its conditions are unmet.",
    "DEVELOPING": "The pattern is taking shape but the trigger is some distance away.",
    "APPROACHING_TRIGGER": "Price is close to the trigger level; the setup is not entered yet.",
    "TRIGGERED": "The trigger level has been crossed but confirmation is incomplete.",
    "CONFIRMED": "The trigger was crossed and the confirmation conditions were met.",
    "FAILED": "The setup triggered and then lost the level it needed to hold.",
    "INVALIDATED": "A condition the setup depends on no longer holds.",
    "EXPIRED": "The pattern is too old or too extended to be the trade it was.",
}

#: Beyond this above the breakout level, the entry is chasing rather than taking
#: the setup. Matches Phase 4's EXTENDED_PCT so the two engines agree.
EXTENDED_PCT = 6.0
#: Within this of the trigger, the setup counts as approaching it.
APPROACHING_PCT = 2.0
#: Volume multiple a confirmed breakout carries.
CONFIRM_VOLUME_X = 1.5

QUALITIES = ("high", "moderate", "low")


@dataclass
class ClassifiedSetup:
    key: str
    name: str
    description: str
    status: str
    status_meaning: str = ""
    direction: str = "long"
    quality: str = "low"                    # high | moderate | low
    evidence: List[str] = field(default_factory=list)
    confirmation_conditions: List[str] = field(default_factory=list)
    entry_trigger: Optional[str] = None
    invalidation: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)

    @property
    def actionable(self) -> bool:
        """Whether an entry may be considered now, as opposed to watched."""
        return self.status in ACTIONABLE_STATUSES and self.quality in ("high", "moderate")

    @property
    def developing(self) -> bool:
        return self.status in ("FORMING", "DEVELOPING", "APPROACHING_TRIGGER")

    @property
    def dead(self) -> bool:
        return self.status in DEAD_STATUSES


@dataclass
class SetupClassification:
    symbol: str
    setups: List[ClassifiedSetup] = field(default_factory=list)
    primary: Optional[ClassifiedSetup] = None
    conclusion: str = "NO SETUP IDENTIFIED"
    reasons_none: List[str] = field(default_factory=list)
    unavailable_reason: Optional[str] = None

    @property
    def actionable_setups(self) -> List[ClassifiedSetup]:
        return [s for s in self.setups if s.actionable]

    @property
    def developing_setups(self) -> List[ClassifiedSetup]:
        return [s for s in self.setups if s.developing]


#: Ranking used to pick the primary setup: later life stage first, then quality.
_STATUS_RANK = {s: i for i, s in enumerate(("FORMING", "DEVELOPING", "APPROACHING_TRIGGER", "TRIGGERED", "CONFIRMED"))}
_QUALITY_RANK = {"low": 0, "moderate": 1, "high": 2}


def _pct(from_value: float, to_value: float) -> float:
    return (to_value - from_value) / from_value * 100.0


#: Phase 4 setup key -> (Phase 6 key, name, description).
PHASE4_KEYS: Dict[str, tuple] = {
    "breakout": (
        "breakout", "Breakout",
        "Price has broken, or is approaching, the level that has been capping it.",
    ),
    "pullback": (
        "pullback_uptrend", "Pullback in an uptrend",
        "An established uptrend has eased back rather than broken.",
    ),
    "continuation": (
        "trend_continuation", "Trend continuation",
        "An intact trend whose structure is still making higher highs and higher lows.",
    ),
    "consolidation": (
        "consolidation_breakout", "Consolidation",
        "Price has compressed into a tight range; a break would resolve it.",
    ),
}

#: Phase 4 status -> (Phase 6 status, quality hint). A status absent from this
#: table means the setup is not present at all and is skipped rather than being
#: mapped to something that sounds like a setup.
_PHASE4_STATUS: Dict[str, tuple] = {
    "confirmed": ("CONFIRMED", "high"),
    "breakout_detected": ("TRIGGERED", "moderate"),
    "approaching": ("APPROACHING_TRIGGER", "moderate"),
    "developing": ("DEVELOPING", "low"),
    "extended": ("EXPIRED", "low"),
    "potential_entry": ("TRIGGERED", "high"),
    "confirmation_pending": ("TRIGGERED", "moderate"),
    "trend_damaged": ("INVALIDATED", "low"),
    "deteriorating": ("FAILED", "low"),
    "active": ("CONFIRMED", "moderate"),
    "pending": ("DEVELOPING", "low"),
    "consolidating": ("DEVELOPING", "low"),
}


def _map_phase4_status(
    key: str, status: str, relative_volume: Optional[float]
) -> Optional[tuple]:
    """Phase 4's status in Phase 6 terms, or None when there is no setup."""
    if key not in PHASE4_KEYS:
        return None
    mapped = _PHASE4_STATUS.get(status)
    if mapped is None:
        return None
    lifecycle, hint = mapped
    # A break the market did not participate in is not a confirmed break,
    # whatever the pattern detector called it.
    if (
        key == "breakout"
        and lifecycle == "CONFIRMED"
        and relative_volume is not None
        and relative_volume < CONFIRM_VOLUME_X
    ):
        return "TRIGGERED", "low"
    return lifecycle, hint


def _quality(confidence: str, hint: str, uptrend: bool) -> str:
    """Phase 4 confidence and the lifecycle hint, tempered by trend agreement."""
    rank = {"low": 0, "medium": 1, "high": 2}
    combined = (rank.get(confidence, 0) + rank.get({"low": "low", "moderate": "medium", "high": "high"}[hint], 0)) / 2.0
    if not uptrend:
        combined -= 0.5
    return "high" if combined >= 1.5 else "moderate" if combined >= 0.75 else "low"


def classify_setups(inputs: DecisionInputs) -> SetupClassification:
    """Identify every named setup present, with its life stage. Never raises."""
    out = SetupClassification(symbol=inputs.symbol)
    technical = inputs.technical

    if technical is None or technical.price is None:
        out.unavailable_reason = inputs.errors.get(
            "technical", "no technical analysis was available to classify"
        )
        out.conclusion = "NO SETUP IDENTIFIED - no price structure was available."
        return out

    if technical.status in ("insufficient", "failed"):
        out.unavailable_reason = (
            f"The technical engine reported '{technical.status}' on "
            f"{technical.candles_analysed} usable candle(s), so no pattern can be classified."
        )
        out.conclusion = "NO SETUP IDENTIFIED - " + out.unavailable_reason
        return out

    price = technical.price
    trend = technical.trend
    momentum = technical.momentum
    volume = technical.volume
    structure = technical.structure
    levels = technical.levels
    volatility = technical.volatility
    degraded = technical.status == "degraded"

    relative_volume = volume.relative if volume else None
    volume_confirms = volume.confirms_price if volume else None
    uptrend = bool(trend and trend.classification in ("bullish", "strong_bullish"))
    downtrend = bool(trend and trend.classification in ("bearish", "strong_bearish"))
    breakout_level = levels.breakout_level if levels else None
    nearest_resistance = levels.nearest_resistance if levels else None
    nearest_support = levels.nearest_support if levels else None

    # Degraded history suppresses Phase 4's own setups; the Phase 6 additions
    # below must not become a back door to a setup the quality gate refused.
    extras_allowed = technical.status == "ok"

    def add(setup: ClassifiedSetup) -> None:
        if any(existing.key == setup.key for existing in out.setups):
            return  # one entry per named setup, whichever engine found it first
        setup.status_meaning = STATUS_MEANING[setup.status]
        if degraded:
            setup.risks.append(
                "The data-quality gate marked this history degraded, so every level below is "
                "less reliable than it looks."
            )
            if setup.quality == "high":
                setup.quality = "moderate"
        out.setups.append(setup)

    # --- 1. The four setups Phase 4 already detects --------------------------
    # Phase 4 owns breakout, pullback, continuation and consolidation detection.
    # Re-deriving them here would let the two engines disagree about the same
    # chart, so this maps Phase 4's own status onto the Phase 6 lifecycle and
    # keeps its evidence.
    for base in (technical.setups.setups if technical.setups else []):
        mapped = _map_phase4_status(base.key, base.status, relative_volume)
        if mapped is None:
            continue
        status, quality_hint = mapped
        levels = (technical.trade_levels or {}).get(base.key)
        setup = ClassifiedSetup(
            key=PHASE4_KEYS[base.key][0],
            name=PHASE4_KEYS[base.key][1],
            description=PHASE4_KEYS[base.key][2],
            status=status,
            quality=_quality(base.confidence, quality_hint, uptrend),
            evidence=list(base.evidence[:4]),
            confirmation_conditions=list(base.conditions_to_confirm),
            risks=list(base.concerns),
        )
        if base.invalidation:
            setup.invalidation.append(base.invalidation)
        if levels is not None and levels.entry_trigger:
            setup.entry_trigger = levels.entry_trigger
        elif levels is not None and levels.refused_because:
            setup.risks.extend(levels.refused_because[:2])
        add(setup)

    # --- 2. Breakout retest --------------------------------------------------
    if (
        extras_allowed
        and breakout_level is not None
        and structure is not None
        and structure.recent_breakout
        and 0 <= _pct(breakout_level, price) <= 2.0
    ):
        add(ClassifiedSetup(
            "breakout_retest", "Breakout retest",
            "Price broke out and has come back to test the level from above.",
            "APPROACHING_TRIGGER" if volume_confirms is not True else "TRIGGERED",
            quality="high" if uptrend else "moderate",
            evidence=[
                f"A recent breakout is on the chart and price {price:.2f} is back within "
                f"{_pct(breakout_level, price):.1f}% of the {breakout_level:.2f} level.",
            ],
            entry_trigger=(
                f"A hold and turn up from {breakout_level:.2f}, confirmed by a close above the "
                f"prior session's high."
            ),
            confirmation_conditions=["The level holds as support on a closing basis."],
            invalidation=[f"A daily close below {breakout_level:.2f} turns the retest into a "
                          f"failed breakout."],
            risks=["A retest that fails is a failed breakout, which often reverses hard."],
        ))

    # --- 5. Momentum continuation -------------------------------------------
    if (
        extras_allowed
        and momentum is not None
        and momentum.classification in ("bullish", "strong_bullish")
        and momentum.rsi14 is not None
    ):
        overbought = momentum.rsi14 >= 75
        add(ClassifiedSetup(
            "momentum_continuation", "Momentum continuation",
            "Momentum is expanding in the direction of the trend.",
            "EXPIRED" if overbought else "TRIGGERED" if uptrend else "DEVELOPING",
            quality="low" if overbought else "moderate",
            evidence=[
                f"{momentum.label}, RSI {momentum.rsi14:.1f}"
                + (f", MACD {momentum.macd_cross}" if momentum.macd_cross else ""),
            ],
            entry_trigger="A close above the prior session's high while momentum holds.",
            confirmation_conditions=["The MACD histogram keeps expanding."],
            invalidation=["A momentum rollover: a lower MACD histogram with a lower close."],
            risks=(
                [f"RSI at {momentum.rsi14:.1f} is stretched; momentum entries here are often "
                 f"the last ones in."] if overbought else
                ["Momentum turns before price, so this setup needs a tight invalidation."]
            ),
        ))

    # --- 6 and 7. Range and consolidation breakouts -------------------------
    # Guarded against a downtrend: a long range-break setup inside a falling
    # market is a countertrend bet, not a continuation, and offering it as the
    # same pattern would be misleading.
    if (
        extras_allowed
        and structure is not None
        and structure.range_high is not None
        and structure.range_low is not None
        and not downtrend
    ):
        span = _pct(structure.range_low, structure.range_high)
        inside = structure.range_low <= price <= structure.range_high
        key, name, description = (
            ("consolidation_breakout", "Consolidation breakout",
             "Price has compressed into a tight range; a break would resolve it.")
            if structure.compression else
            ("range_breakout", "Range breakout",
             "Price has been bounded by a range; a break of either edge would resolve it.")
        )
        distance_to_high = _pct(price, structure.range_high)
        add(ClassifiedSetup(
            key, name, description,
            "APPROACHING_TRIGGER" if inside and distance_to_high <= APPROACHING_PCT
            else "DEVELOPING" if inside else "TRIGGERED",
            quality="moderate" if structure.compression else "low",
            evidence=[
                f"Range {structure.range_low:.2f} to {structure.range_high:.2f} "
                f"({span:.1f}% wide); price {price:.2f} is "
                + ("inside it." if inside else "outside it."),
            ],
            entry_trigger=(
                f"A daily close above {structure.range_high:.2f} with volume confirmation."
            ),
            confirmation_conditions=[
                f"A close beyond {structure.range_high:.2f}.",
                f"Volume at or above {CONFIRM_VOLUME_X:.1f}x the 20-day average.",
            ],
            invalidation=[f"A close below {structure.range_low:.2f} resolves the range the "
                          f"other way."],
            risks=["A range break on no volume usually returns into the range."],
        ))

    # --- 8. Support bounce ---------------------------------------------------
    if (
        extras_allowed
        and nearest_support is not None
        and nearest_support.distance_pct is not None
        and abs(nearest_support.distance_pct) <= 3.0
        and not downtrend
    ):
        add(ClassifiedSetup(
            "support_bounce", "Support bounce",
            "Price is at a support zone that has held before.",
            "APPROACHING_TRIGGER",
            quality="moderate" if nearest_support.touches >= 2 else "low",
            evidence=[
                f"Support zone {nearest_support.lower:.2f} to {nearest_support.upper:.2f}, "
                f"{nearest_support.touches} touch(es), {nearest_support.distance_pct:+.1f}% away.",
            ],
            entry_trigger=(
                "A reversal confirmed by a close above the prior session's high while inside "
                "the zone. Being at support is not itself an entry."
            ),
            confirmation_conditions=["A bullish reversal candle inside the zone.",
                                     "A close back above the zone's upper edge."],
            invalidation=[f"A daily close below {nearest_support.lower:.2f}."],
            risks=["Support holds until it does not; a zone that breaks usually breaks fast."],
        ))

    # --- 9. Reversal ---------------------------------------------------------
    if extras_allowed and structure is not None and structure.structure_shift == "bullish" and downtrend:
        add(ClassifiedSetup(
            "reversal", "Reversal setup",
            "A downtrend has produced its first higher low, which may be a turn.",
            "FORMING", quality="low",
            evidence=[f"{structure.label}; structure shift reads bullish while {trend.label}."],
            entry_trigger="A close above the most recent swing high, which would confirm the turn.",
            confirmation_conditions=["A higher high after the higher low.",
                                     "Volume expanding on up days rather than down days."],
            invalidation=["A new lower low, which ends the reversal thesis."],
            risks=["Most reversal attempts in a downtrend fail; this is the lowest-probability "
                   "family of setups in the list."],
        ))

    # --- 10. Relative-strength trade ----------------------------------------
    relative = technical.relative_strength_1m
    if extras_allowed and relative is not None and relative >= 5.0 and uptrend:
        add(ClassifiedSetup(
            "relative_strength", "Relative-strength trade",
            "The stock is outperforming the benchmark inside its own uptrend.",
            "TRIGGERED" if inputs.market.direction_is_supportive else "DEVELOPING",
            quality="moderate",
            evidence=[f"{relative:+.1f} percentage points against the benchmark over one month."],
            entry_trigger="A close above the prior session's high while the outperformance holds.",
            confirmation_conditions=["Relative strength stays positive on down days in the index."],
            invalidation=["Relative strength turning negative over the following weeks."],
            risks=["Relative strength is a ranking, not a direction: the strongest stock in a "
                   "falling market can still fall."],
        ))

    # --- conclusion ----------------------------------------------------------
    live = [s for s in out.setups if not s.dead]
    if not out.setups:
        out.reasons_none = _no_setup_reasons(inputs)
        out.conclusion = "NO SETUP IDENTIFIED - " + " ".join(out.reasons_none)
        return out
    if not live:
        out.reasons_none = [
            f"{s.name} is {s.status}: {s.status_meaning}" for s in out.setups
        ]
        out.conclusion = (
            "NO LIVE SETUP - every pattern found is expired, failed or invalidated."
        )
        return out

    out.primary = sorted(
        live,
        key=lambda s: (_STATUS_RANK.get(s.status, -1), _QUALITY_RANK[s.quality]),
        reverse=True,
    )[0]
    out.conclusion = (
        f"{out.primary.name} - {out.primary.status}. "
        f"{len(out.actionable_setups)} actionable, {len(out.developing_setups)} developing."
    )
    return out


def _no_setup_reasons(inputs: DecisionInputs) -> List[str]:
    """Why nothing matched. Stated per missing precondition, not generically."""
    reasons: List[str] = []
    technical = inputs.technical
    if technical is None:
        return ["No technical analysis was available."]
    if technical.trend is None or technical.trend.classification == "neutral":
        reasons.append("The trend is neutral, so no directional setup has a base.")
    if technical.trend is not None and technical.trend.classification in ("bearish", "strong_bearish"):
        reasons.append("The trend is down, and this build plans long swing setups only.")
    if technical.levels is None or technical.levels.breakout_level is None:
        reasons.append("No breakout level could be identified from the swing points.")
    if technical.structure is not None and technical.structure.pullback_pct is None:
        reasons.append("No measurable pullback from a recent high.")
    if technical.status == "degraded":
        reasons.append("The price history is degraded, which suppresses setup detection.")
    return reasons or ["None of the eleven supported patterns matched this chart."]
