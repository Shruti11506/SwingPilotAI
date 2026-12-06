"""Transaction cost and net-risk calculator (section 12).

This does NOT reimplement the charge model. Phase 6 already built a configurable
one in app.decision.scenarios.estimate_charges, with every statutory component
itemised and a per-broker override dict. Reimplementing it here would be exactly
the duplication the brief warns against, so this module wraps it and adds the
net-risk arithmetic Phase 7 needs on top.

Every figure is an ESTIMATE and is labelled as one; the exact amount depends on
the broker and the fills, which this tool does not know.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional

from app.decision.scenarios import (
    CHARGES_NOTE,
    DEFAULT_CHARGES,
    DEFAULT_SLIPPAGE_PCT,
    ChargeEstimate,
    estimate_charges,
)


@dataclass
class NetRisk:
    """Gross, charges, slippage and net at the stop and at the targets."""

    quantity: int = 0
    entry_price: float = 0.0
    stop_loss: float = 0.0
    capital_required: float = 0.0

    gross_risk: float = 0.0                       # planned loss at the stop, pre-cost
    estimated_entry_charges: float = 0.0
    estimated_exit_charges_at_stop: float = 0.0
    estimated_slippage: float = 0.0
    net_risk_at_stop: float = 0.0                 # gross risk + round-trip cost

    target1_gross_reward: Optional[float] = None
    target1_net_reward: Optional[float] = None
    target2_gross_reward: Optional[float] = None
    target2_net_reward: Optional[float] = None

    break_even_price: Optional[float] = None
    charges_at_stop: Optional[ChargeEstimate] = None
    note: str = CHARGES_NOTE
    estimated: bool = True


def _round_trip(
    buy_value: float, sell_value: float, rates: Optional[Dict[str, float]], slippage_pct: float
) -> ChargeEstimate:
    return estimate_charges(buy_value, sell_value, rates=rates, slippage_pct=slippage_pct)


def net_risk(
    quantity: int,
    entry_price: float,
    stop_loss: float,
    target1: Optional[float] = None,
    target2: Optional[float] = None,
    direction: str = "long",
    rates: Optional[Dict[str, float]] = None,
    slippage_pct: float = DEFAULT_SLIPPAGE_PCT,
) -> NetRisk:
    """Gross and estimated-net loss at the stop, and reward at the targets."""
    out = NetRisk(quantity=quantity, entry_price=entry_price, stop_loss=stop_loss)
    if quantity <= 0 or entry_price <= 0:
        return out

    buy_value = round(quantity * entry_price, 2)
    out.capital_required = buy_value

    def per_share(level: float) -> float:
        delta = (level - entry_price) if direction == "long" else (entry_price - level)
        return delta

    # --- loss at the stop ---------------------------------------------------
    stop_value = round(quantity * stop_loss, 2)
    gross_loss = abs(round(quantity * per_share(stop_loss), 2))
    charges = _round_trip(buy_value, stop_value, rates, slippage_pct)
    out.gross_risk = gross_loss
    out.estimated_slippage = charges.slippage
    out.charges_at_stop = charges
    out.estimated_entry_charges = round(
        charges.stt / 2 + charges.exchange / 2 + charges.stamp_duty, 2
    )
    out.estimated_exit_charges_at_stop = round(charges.total - charges.slippage, 2)
    # Net loss is the gross loss plus the whole round-trip frictional cost.
    out.net_risk_at_stop = round(gross_loss + charges.total, 2)

    # --- reward at the targets ---------------------------------------------
    for level, gross_attr, net_attr in (
        (target1, "target1_gross_reward", "target1_net_reward"),
        (target2, "target2_gross_reward", "target2_net_reward"),
    ):
        if level is None:
            continue
        gross = round(quantity * per_share(level), 2)
        exit_value = round(quantity * level, 2)
        target_charges = _round_trip(buy_value, exit_value, rates, slippage_pct)
        setattr(out, gross_attr, gross)
        setattr(out, net_attr, round(gross - target_charges.total, 2))

    # --- break-even ---------------------------------------------------------
    # The exit price that nets to zero after an entry at entry_price, allowing
    # for the round-trip cost on a near-break-even sell.
    near = _round_trip(buy_value, buy_value, rates, slippage_pct)
    cost_per_share = round(near.total / quantity, 4) if quantity else 0.0
    out.break_even_price = round(
        entry_price + cost_per_share if direction == "long" else entry_price - cost_per_share, 2
    )
    return out


def charge_rates(overrides: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    """The active charge-rate table: Phase 6 defaults plus any user overrides."""
    return {**DEFAULT_CHARGES, **(overrides or {})}
