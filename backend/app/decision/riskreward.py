"""Deterministic risk/reward arithmetic (section 6).

Every number a trade plan shows is computed here, in Python, from levels that
came from the chart. No model is ever asked to do this arithmetic: a language
model that is 99% right about a division is 100% wrong about a stop loss.

The module validates before it calculates and refuses rather than returning a
figure it cannot stand behind:

  * a stop on the wrong side of the entry is rejected, not silently absolved;
  * a target on the wrong side of the entry is rejected;
  * a zero or negative risk per share is rejected rather than producing an
    infinite ratio;
  * an entry zone's headline ratio is calculated at the zone's MIDPOINT, which
    is the convention Phase 4 already publishes - two engines quoting different
    ratios for the same plan is worse than one convention - and the ratio at
    the worst edge of the zone is reported beside it, so the reader can see how
    much the plan depends on the fill.
"""

from dataclasses import dataclass, field
from typing import List, Optional

#: Risk/reward at or above this is acceptable for a swing trade. Matches
#: Phase 4's MIN_RISK_REWARD so the two engines cannot disagree.
MIN_RISK_REWARD = 1.5
#: Thresholds by stated risk preference. They change what is acceptable, never
#: the arithmetic itself.
MIN_RISK_REWARD_BY_PREFERENCE = {"low": 2.0, "moderate": 1.5, "high": 1.2}
#: A stop further than this from entry is not a swing stop.
MAX_STOP_DISTANCE_PCT = 12.0


@dataclass
class RiskReward:
    direction: str = "long"
    #: The price the arithmetic uses, and why that price.
    entry_used: Optional[float] = None
    entry_basis: str = ""
    entry_low: Optional[float] = None
    entry_high: Optional[float] = None
    stop_loss: Optional[float] = None
    target1: Optional[float] = None
    target2: Optional[float] = None
    risk_per_share: Optional[float] = None
    reward_per_share: Optional[float] = None
    reward_per_share_t2: Optional[float] = None
    risk_reward: Optional[float] = None
    risk_reward_t2: Optional[float] = None
    risk_pct: Optional[float] = None
    reward_pct: Optional[float] = None
    reward_pct_t2: Optional[float] = None
    stop_distance_pct: Optional[float] = None
    target_distance_pct: Optional[float] = None
    #: Same arithmetic at each edge of the entry zone, so the range is visible.
    range_risk_reward_low: Optional[float] = None
    range_risk_reward_high: Optional[float] = None
    #: The ratio at the worst realistic fill. Never better than the headline.
    risk_reward_worst_fill: Optional[float] = None
    risk_pct_worst_fill: Optional[float] = None
    threshold: float = MIN_RISK_REWARD
    meets_threshold: Optional[bool] = None
    valid: bool = False
    errors: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        if not self.valid:
            return "Risk/reward could not be calculated: " + "; ".join(self.errors)
        parts = [
            f"Entry {self.entry_used:.2f} ({self.entry_basis}), stop {self.stop_loss:.2f}, "
            f"target {self.target1:.2f}.",
            f"Risk {self.risk_per_share:.2f} a share ({self.risk_pct:.2f}%), reward "
            f"{self.reward_per_share:.2f} ({self.reward_pct:.2f}%), ratio "
            f"{self.risk_reward:.2f}:1 against a {self.threshold:.1f}:1 threshold.",
        ]
        if self.target2 is not None and self.risk_reward_t2 is not None:
            parts.append(
                f"Second target {self.target2:.2f} would be {self.risk_reward_t2:.2f}:1."
            )
        if self.risk_reward_worst_fill is not None:
            parts.append(
                f"At the worst fill in the zone it is {self.risk_reward_worst_fill:.2f}:1."
            )
        return " ".join(parts)


def _ratio(reward: float, risk: float) -> Optional[float]:
    if risk <= 0:
        return None
    return round(reward / risk, 2)


def calculate_risk_reward(
    entry_low: Optional[float],
    entry_high: Optional[float],
    stop_loss: Optional[float],
    target1: Optional[float],
    target2: Optional[float] = None,
    direction: str = "long",
    risk_preference: str = "moderate",
) -> RiskReward:
    """Risk/reward from levels, or the reasons it cannot be produced."""
    out = RiskReward(direction=direction)
    out.threshold = MIN_RISK_REWARD_BY_PREFERENCE.get(risk_preference, MIN_RISK_REWARD)

    if direction not in ("long", "short"):
        out.errors.append(f"Unsupported direction '{direction}'.")
        return out

    # An entry zone is a range; a single trigger price is a zone of zero width.
    low = entry_low if entry_low is not None else entry_high
    high = entry_high if entry_high is not None else entry_low
    if low is None or high is None:
        out.errors.append("No entry price or entry zone was supplied.")
        return out
    if low > high:
        low, high = high, low
    out.entry_low, out.entry_high = round(low, 2), round(high, 2)

    if stop_loss is None:
        out.errors.append("No stop-loss level was supplied, so risk cannot be measured.")
        return out
    if target1 is None:
        out.errors.append("No first target was supplied, so reward cannot be measured.")
        return out
    for name, value in (("entry", low), ("stop", stop_loss), ("target", target1)):
        if value <= 0:
            out.errors.append(f"The {name} level {value} is not a usable price.")
            return out

    # The midpoint of the zone is the headline, matching Phase 4. The worst
    # edge is computed below and reported beside it.
    if high != low:
        out.entry_used = round((low + high) / 2.0, 2)
        out.entry_basis = f"the midpoint of the {low:.2f} to {high:.2f} entry zone"
    else:
        out.entry_used = round(low, 2)
        out.entry_basis = "the trigger price"
    entry = out.entry_used
    out.stop_loss = round(stop_loss, 2)
    out.target1 = round(target1, 2)
    out.target2 = round(target2, 2) if target2 is not None else None

    # --- direction validation ----------------------------------------------
    if direction == "long":
        if stop_loss >= entry:
            out.errors.append(
                f"For a long trade the stop ({stop_loss:.2f}) must sit below the entry "
                f"({entry:.2f}). This level would be triggered immediately."
            )
        if target1 <= entry:
            out.errors.append(
                f"For a long trade the target ({target1:.2f}) must sit above the entry "
                f"({entry:.2f})."
            )
        if out.target2 is not None and out.target2 <= out.target1:
            out.errors.append(
                f"The second target ({out.target2:.2f}) must sit beyond the first "
                f"({out.target1:.2f})."
            )
    else:
        if stop_loss <= entry:
            out.errors.append(
                f"For a short trade the stop ({stop_loss:.2f}) must sit above the entry "
                f"({entry:.2f})."
            )
        if target1 >= entry:
            out.errors.append(
                f"For a short trade the target ({target1:.2f}) must sit below the entry "
                f"({entry:.2f})."
            )
        if out.target2 is not None and out.target2 >= out.target1:
            out.errors.append(
                f"The second target ({out.target2:.2f}) must sit beyond the first "
                f"({out.target1:.2f})."
            )
    if out.errors:
        return out

    # --- arithmetic ----------------------------------------------------------
    risk = abs(entry - stop_loss)
    if risk <= 0:
        out.errors.append("Risk per share works out at zero, so no ratio can be calculated.")
        return out

    reward = abs(target1 - entry)
    out.risk_per_share = round(risk, 2)
    out.reward_per_share = round(reward, 2)
    out.risk_reward = _ratio(reward, risk)
    out.risk_pct = round(risk / entry * 100.0, 2)
    out.reward_pct = round(reward / entry * 100.0, 2)
    out.stop_distance_pct = out.risk_pct
    out.target_distance_pct = out.reward_pct

    if out.target2 is not None:
        reward2 = abs(out.target2 - entry)
        out.reward_per_share_t2 = round(reward2, 2)
        out.risk_reward_t2 = _ratio(reward2, risk)
        out.reward_pct_t2 = round(reward2 / entry * 100.0, 2)

    # The same arithmetic at both edges of the zone, so a wide zone cannot hide
    # how much the ratio depends on the fill.
    if out.entry_low != out.entry_high:
        for edge, attribute in ((out.entry_low, "range_risk_reward_low"),
                                (out.entry_high, "range_risk_reward_high")):
            edge_risk = abs(edge - stop_loss)
            if edge_risk > 0:
                setattr(out, attribute, _ratio(abs(target1 - edge), edge_risk))
        worst_edge = out.entry_high if direction == "long" else out.entry_low
        worst_risk = abs(worst_edge - stop_loss)
        if worst_risk > 0:
            out.risk_reward_worst_fill = _ratio(abs(target1 - worst_edge), worst_risk)
            out.risk_pct_worst_fill = round(worst_risk / worst_edge * 100.0, 2)
        out.notes.append(
            f"At the worst realistic fill ({worst_edge:.2f}, the "
            f"{'top' if direction == 'long' else 'bottom'} of the zone) the ratio is "
            f"{out.risk_reward_worst_fill}:1 rather than {out.risk_reward}:1. The headline "
            f"figures use the zone midpoint {out.entry_used:.2f}."
        )

    if out.risk_pct is not None and out.risk_pct > MAX_STOP_DISTANCE_PCT:
        out.notes.append(
            f"The stop sits {out.risk_pct:.2f}% away, beyond the {MAX_STOP_DISTANCE_PCT:.0f}% "
            f"that makes a swing trade practical."
        )

    out.meets_threshold = out.risk_reward is not None and out.risk_reward >= out.threshold
    out.valid = True
    if not out.meets_threshold:
        out.notes.append(
            f"{out.risk_reward:.2f}:1 is below the {out.threshold:.1f}:1 threshold for a "
            f"'{risk_preference}' risk preference, so this plan does not pay for its own risk."
        )
    return out
