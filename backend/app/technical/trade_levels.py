"""Conditional technical levels (section 13).

Everything here is HYPOTHETICAL and CONDITIONAL. These are levels implied by the
chart, not a recommendation, not a prediction, and not a position size.

A plan is refused outright when entry is unclear, the stop is not structurally
justified, no target has a technical basis, risk/reward is poor, or the stock is
extended. Refusing is the normal outcome, not an error.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.technical.setups import AnalysisBundle, Setup

#: Minimum reward-to-risk worth writing down for a swing trade.
MIN_RISK_REWARD = 1.5
#: Stop padding beyond structure, in ATR multiples.
ATR_STOP_BUFFER = 0.5
#: A stop further than this from entry makes the trade impractical.
MAX_STOP_DISTANCE_PCT = 12.0

DISCLAIMER = (
    "Hypothetical conditional technical levels derived from chart structure. "
    "Not advice, not a prediction, and not a position size."
)


@dataclass
class TradeLevels:
    available: bool = False
    setup_key: Optional[str] = None
    entry_zone_low: Optional[float] = None
    entry_zone_high: Optional[float] = None
    entry_trigger: Optional[str] = None
    stop_loss: Optional[float] = None
    stop_basis: Optional[str] = None
    invalidation: Optional[str] = None
    target1: Optional[float] = None
    target1_basis: Optional[str] = None
    target2: Optional[float] = None
    target2_basis: Optional[str] = None
    risk_per_share: Optional[float] = None
    reward_per_share: Optional[float] = None
    risk_reward: Optional[float] = None
    distance_to_entry_pct: Optional[float] = None
    stop_distance_pct: Optional[float] = None
    deterioration: List[str] = field(default_factory=list)
    refused_because: List[str] = field(default_factory=list)
    disclaimer: str = DISCLAIMER


def calculate_levels(b: AnalysisBundle, setup: Setup) -> TradeLevels:
    levels = TradeLevels(setup_key=setup.key)
    price = b.price
    atr_value = b.volatility.atr14

    if not setup.valid:
        levels.refused_because.append(f"{setup.name} is not a valid setup ({setup.status_label}).")
        return levels
    if setup.key == "consolidation":
        levels.refused_because.append(
            "A consolidation has no directional entry until it resolves, so no levels are derived."
        )
        return levels
    if b.data_degraded:
        levels.refused_because.append("Data quality is degraded; levels would not be trustworthy.")
        return levels
    if atr_value is None:
        levels.refused_because.append("ATR unavailable, so no stop distance can be justified.")
        return levels

    # --- entry --------------------------------------------------------------
    if setup.key == "breakout":
        zone = b.levels.nearest_resistance
        if zone is not None:
            levels.entry_zone_low = round(zone.upper, 2)
            levels.entry_zone_high = round(zone.upper * 1.015, 2)
            levels.entry_trigger = (
                f"A daily close above {zone.upper:,.2f} on at least 1.5x average volume."
            )
        elif b.levels.recent_high:
            levels.entry_zone_low = round(b.levels.recent_high, 2)
            levels.entry_zone_high = round(b.levels.recent_high * 1.015, 2)
            levels.entry_trigger = f"A daily close above the recent high {b.levels.recent_high:,.2f}."
        else:
            levels.refused_because.append("No resistance or recent high to define an entry.")
            return levels
    else:  # pullback or continuation
        ema20 = b.trend.emas.get("ema20")
        support = b.levels.nearest_support
        anchor = support.upper if support else ema20
        if anchor is None:
            levels.refused_because.append("No support zone or EMA20 to anchor an entry.")
            return levels
        levels.entry_zone_low = round(min(anchor, price) * 0.995, 2)
        levels.entry_zone_high = round(max(anchor, price) * 1.005, 2)
        levels.entry_trigger = (
            f"A candle closing higher from the {levels.entry_zone_low:,.2f}-"
            f"{levels.entry_zone_high:,.2f} area, with momentum turning up."
        )

    entry = (levels.entry_zone_low + levels.entry_zone_high) / 2.0
    levels.distance_to_entry_pct = round((entry - price) / price * 100.0, 2)

    # --- stop: structure first, ATR only as padding -------------------------
    support = b.levels.nearest_support
    if support is not None:
        levels.stop_loss = round(support.lower - ATR_STOP_BUFFER * atr_value, 2)
        levels.stop_basis = (
            f"{ATR_STOP_BUFFER} ATR below the support zone "
            f"{support.lower:,.2f}-{support.upper:,.2f} ({support.touches} touches)."
        )
    elif b.structure.swing_lows:
        swing = b.structure.swing_lows[-1].price
        levels.stop_loss = round(swing - ATR_STOP_BUFFER * atr_value, 2)
        levels.stop_basis = f"{ATR_STOP_BUFFER} ATR below the last swing low at {swing:,.2f}."
    else:
        levels.refused_because.append(
            "No support zone or swing low to place a structural stop. An ATR-only stop "
            "has no invalidation behind it, so no plan is produced."
        )
        return levels

    if levels.stop_loss >= entry:
        levels.refused_because.append("The structural stop sits above the entry: the setup is upside-down.")
        return levels

    levels.risk_per_share = round(entry - levels.stop_loss, 2)
    levels.stop_distance_pct = round(levels.risk_per_share / entry * 100.0, 2)
    if levels.stop_distance_pct > MAX_STOP_DISTANCE_PCT:
        levels.refused_because.append(
            f"The structural stop is {levels.stop_distance_pct:.2f}% away, beyond the "
            f"{MAX_STOP_DISTANCE_PCT}% that makes a swing trade practical."
        )
        return levels

    levels.invalidation = (
        setup.invalidation
        or f"A daily close below {levels.stop_loss:,.2f} invalidates the idea."
    )

    # --- targets: a technical basis, or none --------------------------------
    overhead = [z for z in b.levels.resistance if z.mid > entry]
    overhead.sort(key=lambda z: z.mid)
    if overhead:
        levels.target1 = round(overhead[0].lower, 2)
        levels.target1_basis = (
            f"The next resistance zone {overhead[0].lower:,.2f}-{overhead[0].upper:,.2f} "
            f"({overhead[0].touches} touches)."
        )
        if len(overhead) > 1:
            levels.target2 = round(overhead[1].lower, 2)
            levels.target2_basis = f"The following resistance zone near {overhead[1].mid:,.2f}."
    elif b.structure.range_high and b.structure.range_high > entry:
        levels.target1 = round(b.structure.range_high, 2)
        levels.target1_basis = f"The high of the recent range at {b.structure.range_high:,.2f}."
    else:
        levels.refused_because.append(
            "There is no resistance zone or range high above the entry, so no target has a "
            "technical basis. A risk-multiple target alone would be invented."
        )
        return levels

    levels.reward_per_share = round(levels.target1 - entry, 2)
    if levels.reward_per_share <= 0:
        levels.refused_because.append("The nearest technical target sits below the entry.")
        return levels

    levels.risk_reward = round(levels.reward_per_share / levels.risk_per_share, 2)
    if levels.risk_reward < MIN_RISK_REWARD:
        levels.refused_because.append(
            f"Risk/reward is {levels.risk_reward:.2f}:1, below the {MIN_RISK_REWARD}:1 "
            f"minimum. The nearest resistance is too close to the entry to pay for the stop."
        )
        return levels

    # Supplementary only, never a substitute for a technical target.
    if levels.target2 is None:
        levels.target2 = round(entry + 2.0 * levels.risk_per_share, 2)
        levels.target2_basis = (
            "A supplementary 2R level, shown only because a second technical zone was not "
            "found. It has no structural basis of its own."
        )

    if setup.status == "extended":
        levels.deterioration.append("Price is already extended beyond the entry zone.")
    if b.trend.deterioration:
        levels.deterioration.extend(b.trend.deterioration)
    levels.deterioration.append(
        "These levels assume current structure holds; a close beyond the invalidation "
        "ends the setup."
    )

    levels.available = True
    return levels
