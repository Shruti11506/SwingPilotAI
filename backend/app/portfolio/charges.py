"""Per-leg statutory charges for recorded trades (reuses Phase 6, section 12).

This does NOT reimplement the charge model. app.decision.scenarios.estimate_charges
already itemises every Indian statutory component with per-broker overrides;
this wraps it for a single leg (an entry OR an exit) and returns a Decimal.

Slippage is deliberately zero here: a RECORDED trade uses the actual fill price,
so there is no slippage to assume — assuming any would double-count a cost the
fill price already reflects. (Phase 6/7 keep slippage for HYPOTHETICAL scenarios.)
"""

from typing import Dict, Optional

from app.decision.scenarios import estimate_charges
from app.portfolio.money import D, money


def entry_charges(quantity: int, fill_price, rates: Optional[Dict[str, float]] = None):
    """Statutory cost of a buy leg, as Decimal. Deterministic, no slippage."""
    buy_value = float(D(quantity) * D(fill_price))
    est = estimate_charges(buy_value, 0.0, rates=rates, slippage_pct=0.0)
    return money(est.total)


def exit_charges(quantity: int, fill_price, rates: Optional[Dict[str, float]] = None):
    """Statutory cost of a sell leg, as Decimal."""
    sell_value = float(D(quantity) * D(fill_price))
    est = estimate_charges(0.0, sell_value, rates=rates, slippage_pct=0.0)
    return money(est.total)
