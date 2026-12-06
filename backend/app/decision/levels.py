"""Entry, stop-loss and target generation, with plan validation (section 5).

Phase 4 already derives conditional levels for the four setups it detects, and
this module uses those when they exist rather than deriving a second, slightly
different set - two engines quoting different stops for the same chart is worse
than having one.

For the setups Phase 6 adds, levels are derived here from the same raw material
Phase 4 uses: real swing points, real support and resistance zones, and ATR.
Nothing is ever interpolated, rounded into a "nice" number, or produced from a
risk multiple alone. If the chart has no level, the plan is refused.

Every plan is conditional by construction. The entry is expressed as a trigger
that has to happen ("a daily close above X with volume confirmation"), never as
an instruction to buy.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from app.decision.classify import ClassifiedSetup
from app.decision.inputs import DecisionInputs
from app.decision.riskreward import (
    MAX_STOP_DISTANCE_PCT,
    RiskReward,
    calculate_risk_reward,
)

#: ATR multiple placed below the structural level, so a stop is not sitting
#: exactly on the level everyone else can see.
ATR_STOP_BUFFER = 0.5
#: An entry zone this far above the trigger is chasing.
ENTRY_ZONE_PCT = 1.5


@dataclass
class TradeLevelPlan:
    setup_key: Optional[str] = None
    setup_name: Optional[str] = None
    direction: str = "long"
    available: bool = False
    source: str = ""                       # which engine produced the levels
    entry_zone_low: Optional[float] = None
    entry_zone_high: Optional[float] = None
    entry_trigger: Optional[str] = None
    entry_rationale: str = ""
    immediate_entry_justified: Optional[bool] = None
    waiting_preferred: Optional[bool] = None
    waiting_rationale: str = ""
    confirmation_conditions: List[str] = field(default_factory=list)
    stop_loss: Optional[float] = None
    stop_basis: str = ""
    stop_rationale: str = ""
    target1: Optional[float] = None
    target1_basis: str = ""
    target2: Optional[float] = None
    target2_basis: str = ""
    target_rationale: str = ""
    invalidation: List[str] = field(default_factory=list)
    risk_reward: Optional[RiskReward] = None
    refused_because: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    disclaimer: str = (
        "Hypothetical conditional levels derived from chart structure. Not advice, not a "
        "prediction, not a position size, and not an instruction to trade."
    )

    @property
    def refused(self) -> bool:
        return not self.available


def _zone_mid(zone) -> Optional[float]:
    return None if zone is None else zone.mid


def _from_phase4(
    inputs: DecisionInputs, setup: ClassifiedSetup
) -> Optional[TradeLevelPlan]:
    """Phase 4's own levels for a setup it detected, if it produced any."""
    technical = inputs.technical
    if technical is None:
        return None
    # Phase 6 renamed two of Phase 4's keys; map back to ask for the right one.
    reverse = {
        "breakout": "breakout",
        "pullback_uptrend": "pullback",
        "trend_continuation": "continuation",
        "consolidation_breakout": "consolidation",
    }
    phase4_key = reverse.get(setup.key)
    if phase4_key is None:
        return None
    levels = (technical.trade_levels or {}).get(phase4_key)
    if levels is None:
        return None

    plan = TradeLevelPlan(
        setup_key=setup.key, setup_name=setup.name, source="Phase 4 trade levels",
        entry_zone_low=levels.entry_zone_low, entry_zone_high=levels.entry_zone_high,
        entry_trigger=levels.entry_trigger,
        stop_loss=levels.stop_loss, stop_basis=levels.stop_basis or "",
        target1=levels.target1, target1_basis=levels.target1_basis or "",
        target2=levels.target2, target2_basis=levels.target2_basis or "",
        confirmation_conditions=list(setup.confirmation_conditions),
    )
    if levels.invalidation:
        plan.invalidation.append(levels.invalidation)
    plan.refused_because.extend(levels.refused_because)
    plan.warnings.extend(levels.deterioration)
    plan.available = bool(levels.available)
    return plan


def _derive(inputs: DecisionInputs, setup: ClassifiedSetup) -> TradeLevelPlan:
    """Levels for a Phase 6 setup, from real zones and ATR only."""
    plan = TradeLevelPlan(
        setup_key=setup.key, setup_name=setup.name, source="Phase 6 structural derivation",
        confirmation_conditions=list(setup.confirmation_conditions),
        invalidation=list(setup.invalidation),
    )
    technical = inputs.technical
    if technical is None or technical.price is None:
        plan.refused_because.append("No price was available, so no level can be derived.")
        return plan

    price = technical.price
    levels = technical.levels
    structure = technical.structure
    atr = technical.volatility.atr14 if technical.volatility else None

    # --- the trigger level, which must be a real level on the chart ---------
    trigger: Optional[float] = None
    trigger_basis = ""
    if setup.key in ("range_breakout", "consolidation_breakout"):
        if structure is not None and structure.range_high is not None:
            trigger, trigger_basis = structure.range_high, "the range high"
    elif setup.key == "breakout_retest":
        if levels is not None and levels.breakout_level is not None:
            trigger, trigger_basis = levels.breakout_level, "the level that was broken"
    elif setup.key in ("support_bounce", "reversal"):
        if levels is not None and levels.nearest_support is not None:
            trigger = levels.nearest_support.upper
            trigger_basis = "the upper edge of the support zone"
    elif setup.key in ("momentum_continuation", "relative_strength", "high_volume_breakout"):
        if levels is not None and levels.recent_high is not None:
            trigger, trigger_basis = levels.recent_high, "the most recent swing high"

    if trigger is None:
        plan.refused_because.append(
            f"No level on the chart supports a {setup.name.lower()} trigger, and a trigger "
            f"price invented from a round number or a risk multiple would be fiction."
        )
        return plan

    plan.entry_zone_low = round(trigger, 2)
    plan.entry_zone_high = round(trigger * (1 + ENTRY_ZONE_PCT / 100.0), 2)
    plan.entry_trigger = (
        f"Consider entry only on a daily close above {trigger:.2f} ({trigger_basis}), with "
        f"volume at or above 1.5x its 20-day average."
    )
    plan.entry_rationale = (
        f"The trigger is {trigger_basis} at {trigger:.2f}, which is where the setup either "
        f"proves itself or does not. The zone extends {ENTRY_ZONE_PCT:.1f}% above it; beyond "
        f"that the entry is chasing the move."
    )

    # --- the stop, which must invalidate the setup, not just hurt ----------
    stop: Optional[float] = None
    if setup.key in ("range_breakout", "consolidation_breakout"):
        if structure is not None and structure.range_low is not None:
            stop, plan.stop_basis = structure.range_low, "the range low"
    elif setup.key == "breakout_retest":
        if levels is not None and levels.nearest_support is not None:
            stop, plan.stop_basis = levels.nearest_support.lower, "below the support zone"
        elif levels is not None and levels.breakdown_level is not None:
            stop, plan.stop_basis = levels.breakdown_level, "the breakdown level"
    elif setup.key in ("support_bounce", "reversal"):
        if levels is not None and levels.nearest_support is not None:
            stop, plan.stop_basis = levels.nearest_support.lower, "below the support zone"
    else:
        if structure is not None and structure.swing_lows:
            stop = structure.swing_lows[-1].price
            plan.stop_basis = "the most recent swing low"
        elif levels is not None and levels.nearest_support is not None:
            stop, plan.stop_basis = levels.nearest_support.lower, "below the support zone"

    if stop is None:
        plan.refused_because.append(
            "No swing low or support zone sits below the entry, so there is no level whose "
            "loss would invalidate the setup. A stop placed anywhere else would be arbitrary."
        )
        return plan

    if atr is not None:
        stop = stop - ATR_STOP_BUFFER * atr
        plan.stop_basis += f", less {ATR_STOP_BUFFER:g} ATR ({atr:.2f}) of noise room"
    plan.stop_loss = round(stop, 2)
    plan.stop_rationale = (
        f"The stop sits at {plan.stop_loss:.2f}, {plan.stop_basis}. Losing that level means "
        f"the structure this setup is built on no longer holds, which is the only honest "
        f"reason to exit."
    )

    # --- targets, which must be levels price has actually reacted to -------
    resistances = [z for z in (levels.resistance if levels else []) if z.mid > plan.entry_zone_high]
    resistances.sort(key=lambda z: z.mid)
    if resistances:
        plan.target1 = round(resistances[0].mid, 2)
        plan.target1_basis = (
            f"the nearest resistance zone above the entry, {resistances[0].touches} touch(es)"
        )
        if len(resistances) > 1:
            plan.target2 = round(resistances[1].mid, 2)
            plan.target2_basis = "the next resistance zone above it"
    elif levels is not None and levels.recent_high is not None and levels.recent_high > plan.entry_zone_high:
        plan.target1 = round(levels.recent_high, 2)
        plan.target1_basis = "the most recent swing high"

    if plan.target1 is None:
        plan.refused_because.append(
            "There is no resistance zone or swing high above the entry, so no target has a "
            "technical basis. A risk-multiple target alone would be invented."
        )
        return plan
    plan.target_rationale = (
        f"The first target is {plan.target1:.2f}, {plan.target1_basis} - a level price has "
        f"already reacted to, rather than a multiple of the risk."
    )
    if not plan.invalidation:
        plan.invalidation.append(f"A daily close below {plan.stop_loss:.2f}.")
    plan.available = True
    return plan


def _validate(
    plan: TradeLevelPlan, inputs: DecisionInputs, setup: ClassifiedSetup
) -> TradeLevelPlan:
    """Section 5's rejection list, applied after the levels exist."""
    technical = inputs.technical
    price = technical.price if technical else None
    refuse = plan.refused_because.append

    if setup.dead:
        refuse(f"The setup is {setup.status}: {setup.status_meaning}")
    if technical is not None and technical.status in ("insufficient", "failed"):
        refuse(
            f"The technical engine reported '{technical.status}', so these levels have no "
            f"reliable basis."
        )

    if plan.risk_reward is not None and plan.risk_reward.valid:
        rr = plan.risk_reward
        if rr.risk_pct is not None and rr.risk_pct > MAX_STOP_DISTANCE_PCT:
            refuse(
                f"The stop sits {rr.risk_pct:.2f}% from the entry, beyond the "
                f"{MAX_STOP_DISTANCE_PCT:.0f}% that makes a swing trade practical."
            )
        if rr.meets_threshold is False:
            refuse(
                f"Risk/reward is {rr.risk_reward:.2f}:1, below the {rr.threshold:.1f}:1 "
                f"threshold. The target is too close to the entry to pay for the stop."
            )
    elif plan.risk_reward is not None:
        for error in plan.risk_reward.errors:
            refuse(error)

    # Already past the trigger by enough that the setup has become a chase.
    if price is not None and plan.entry_zone_high is not None and plan.entry_zone_low is not None:
        if price > plan.entry_zone_high:
            overshoot = (price - plan.entry_zone_high) / plan.entry_zone_high * 100.0
            if overshoot > 2.0:
                refuse(
                    f"Price {price:.2f} is already {overshoot:.1f}% above the entry zone, so "
                    f"this entry has passed. Waiting for a pullback or a new setup is the "
                    f"only honest answer."
                )
            else:
                plan.warnings.append(
                    f"Price {price:.2f} is just above the entry zone; the fill would be at the "
                    f"top of it or worse."
                )
        if plan.stop_loss is not None and price <= plan.stop_loss:
            refuse(
                f"Price {price:.2f} is already at or below the stop {plan.stop_loss:.2f}, so "
                f"the setup is invalidated rather than pending."
            )

    if plan.refused_because:
        plan.available = False
    return plan


def generate_levels(
    inputs: DecisionInputs, setup: Optional[ClassifiedSetup]
) -> TradeLevelPlan:
    """Levels for one setup, reusing Phase 4's where it has them. Never raises."""
    if setup is None:
        plan = TradeLevelPlan()
        plan.refused_because.append(
            "No setup was identified, so there is nothing to plan an entry for."
        )
        return plan

    plan = _from_phase4(inputs, setup) or _derive(inputs, setup)
    plan.direction = setup.direction

    # Phase 4 refuses with its own reasons; keep them and stop there.
    if plan.refused_because and not plan.available:
        plan.risk_reward = calculate_risk_reward(
            plan.entry_zone_low, plan.entry_zone_high, plan.stop_loss,
            plan.target1, plan.target2, direction=plan.direction,
            risk_preference=inputs.preferences.risk_preference,
        )
        return _validate(plan, inputs, setup)

    plan.risk_reward = calculate_risk_reward(
        plan.entry_zone_low, plan.entry_zone_high, plan.stop_loss,
        plan.target1, plan.target2, direction=plan.direction,
        risk_preference=inputs.preferences.risk_preference,
    )

    # Entry timing: immediate entry is justified only when the trigger has
    # already been met AND confirmed. Everything else is a wait.
    confirmed = setup.status == "CONFIRMED"
    price = inputs.technical.price if inputs.technical else None
    inside_zone = (
        price is not None
        and plan.entry_zone_low is not None
        and plan.entry_zone_high is not None
        and plan.entry_zone_low <= price <= plan.entry_zone_high
    )
    plan.immediate_entry_justified = bool(confirmed and inside_zone)
    plan.waiting_preferred = not plan.immediate_entry_justified
    if plan.immediate_entry_justified:
        plan.waiting_rationale = (
            "The trigger has been met and confirmed and price is inside the entry zone, so "
            "the conditions this plan depends on already hold."
        )
    elif not confirmed:
        plan.waiting_rationale = (
            f"The setup is {setup.status}, not CONFIRMED. Waiting for the stated confirmation "
            f"costs nothing; entering before it is taking the trade on hope."
        )
    else:
        plan.waiting_rationale = (
            "The setup is confirmed but price is outside the entry zone, so the plan is to "
            "wait for price to come back into it rather than chase."
        )

    return _validate(plan, inputs, setup)
