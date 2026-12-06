"""Budget feasibility and profit/loss scenarios (sections 11 and 12).

All arithmetic is deterministic and done here. A model never computes a share
count, a loss or a charge.

Three honesty rules shape this module:

  * **Scenarios are not forecasts.** Every figure is "if price reaches X",
    never "price will reach X". Reaching a target is an assumption, not a
    prediction, and the wording says so.
  * **Gross, charges and net are kept apart.** Statutory charges in India are
    knowable in form but not in exact amount without the broker and the
    execution, so an estimate is labelled an estimate and the rates used are
    returned with the result rather than hidden inside it.
  * **Unused capital is a valid outcome.** The engine never increases the share
    count to consume a budget, and it never shrinks a stop to make a trade fit.

Position sizing as a risk policy - risk per trade, portfolio heat, allocation
across positions - is Phase 7 and is deliberately not implemented here.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.decision.riskreward import RiskReward

#: Default Indian delivery-equity charge rates, as fractions of turnover.
#: These are the published statutory rates at the time of writing and they do
#: change; they are defaults, not promises, and the caller can override them.
DEFAULT_CHARGES: Dict[str, float] = {
    "brokerage_pct": 0.0,              # many discount brokers: zero on delivery
    "brokerage_cap": 20.0,             # per executed order, when a rate applies
    "stt_buy_pct": 0.1,                # securities transaction tax, delivery
    "stt_sell_pct": 0.1,
    "exchange_txn_pct": 0.00297,       # NSE
    "sebi_turnover_pct": 0.0001,
    "stamp_duty_buy_pct": 0.015,
    "gst_pct": 18.0,                   # on brokerage + exchange + SEBI fees
    "dp_charge_sell": 15.0,            # flat, per sell scrip per day
}

CHARGES_NOTE = (
    "Charges are ESTIMATES built from published statutory rates for delivery equity, plus a "
    "configurable brokerage. The exact amount depends on your broker's plan, the exchange, "
    "the settlement and the fills you actually get, none of which this tool knows. Slippage "
    "is shown separately and is an assumption, not a measurement. Treat net figures as "
    "indicative."
)

#: Default slippage assumption, as a percentage of the entry price per side.
DEFAULT_SLIPPAGE_PCT = 0.05

SCENARIO_DISCLAIMER = (
    "Scenario arithmetic, not a forecast. These figures show what WOULD happen if price "
    "reached each level; nothing here says it will. No profit is promised."
)


@dataclass
class ChargeEstimate:
    buy_value: float = 0.0
    sell_value: float = 0.0
    brokerage: float = 0.0
    stt: float = 0.0
    exchange: float = 0.0
    sebi: float = 0.0
    stamp_duty: float = 0.0
    gst: float = 0.0
    dp_charges: float = 0.0
    slippage: float = 0.0
    total: float = 0.0
    rates_used: Dict[str, float] = field(default_factory=dict)
    note: str = CHARGES_NOTE
    estimated: bool = True


@dataclass
class Outcome:
    """One price outcome, gross and estimated-net, with the assumption named."""

    label: str
    price: Optional[float] = None
    assumption: str = ""
    gross_pnl: Optional[float] = None
    gross_pct_on_capital_used: Optional[float] = None
    gross_pct_on_total_capital: Optional[float] = None
    estimated_charges: Optional[float] = None
    estimated_net_pnl: Optional[float] = None
    estimated_net_pct_on_capital_used: Optional[float] = None
    proceeds: Optional[float] = None


@dataclass
class BudgetScenario:
    symbol: str
    feasible: bool = False
    capital: Optional[float] = None
    entry_price: Optional[float] = None
    entry_basis: str = ""
    shares: int = 0
    capital_used: Optional[float] = None
    capital_unused: Optional[float] = None
    utilisation_pct: Optional[float] = None
    risk_per_share: Optional[float] = None
    total_risk: Optional[float] = None
    total_risk_pct_of_capital: Optional[float] = None
    outcomes: List[Outcome] = field(default_factory=list)
    charges: Optional[ChargeEstimate] = None
    within_max_loss: Optional[bool] = None
    notes: List[str] = field(default_factory=list)
    reasons_infeasible: List[str] = field(default_factory=list)
    disclaimer: str = SCENARIO_DISCLAIMER

    @property
    def summary(self) -> str:
        if not self.feasible:
            return "No feasible position: " + "; ".join(self.reasons_infeasible)
        parts = [
            f"{self.shares} share(s) at {self.entry_price:.2f} uses Rs {self.capital_used:,.2f} "
            f"of Rs {self.capital:,.2f} ({self.utilisation_pct:.1f}%), leaving "
            f"Rs {self.capital_unused:,.2f} unused.",
        ]
        if self.total_risk is not None:
            parts.append(
                f"If the stop is reached the gross loss is Rs {self.total_risk:,.2f} "
                f"({self.total_risk_pct_of_capital:.2f}% of capital)."
            )
        return " ".join(parts)


def estimate_charges(
    buy_value: float,
    sell_value: float,
    rates: Optional[Dict[str, float]] = None,
    slippage_pct: float = DEFAULT_SLIPPAGE_PCT,
) -> ChargeEstimate:
    """Estimated round-trip charges on a delivery trade. Deterministic."""
    rates = {**DEFAULT_CHARGES, **(rates or {})}
    out = ChargeEstimate(buy_value=round(buy_value, 2), sell_value=round(sell_value, 2))
    out.rates_used = dict(rates)

    turnover = buy_value + sell_value
    brokerage_rate = rates["brokerage_pct"] / 100.0
    if brokerage_rate > 0:
        per_side_cap = rates["brokerage_cap"]
        out.brokerage = round(
            min(buy_value * brokerage_rate, per_side_cap)
            + min(sell_value * brokerage_rate, per_side_cap),
            2,
        )
    out.stt = round(
        buy_value * rates["stt_buy_pct"] / 100.0 + sell_value * rates["stt_sell_pct"] / 100.0, 2
    )
    out.exchange = round(turnover * rates["exchange_txn_pct"] / 100.0, 2)
    out.sebi = round(turnover * rates["sebi_turnover_pct"] / 100.0, 2)
    out.stamp_duty = round(buy_value * rates["stamp_duty_buy_pct"] / 100.0, 2)
    out.gst = round((out.brokerage + out.exchange + out.sebi) * rates["gst_pct"] / 100.0, 2)
    out.dp_charges = round(rates["dp_charge_sell"], 2) if sell_value > 0 else 0.0
    out.slippage = round(turnover * slippage_pct / 100.0, 2)
    out.total = round(
        out.brokerage + out.stt + out.exchange + out.sebi + out.stamp_duty
        + out.gst + out.dp_charges + out.slippage,
        2,
    )
    return out


def generate_scenarios(
    symbol: str,
    risk_reward: Optional[RiskReward],
    capital: Optional[float],
    max_acceptable_loss: Optional[float] = None,
    charge_rates: Optional[Dict[str, float]] = None,
    slippage_pct: float = DEFAULT_SLIPPAGE_PCT,
) -> BudgetScenario:
    """Shares affordable, capital used, and the outcome at each level."""
    out = BudgetScenario(symbol=symbol, capital=capital)

    if risk_reward is None or not risk_reward.valid:
        out.reasons_infeasible.append(
            "No valid trade levels, so there is nothing to size. "
            + ("; ".join(risk_reward.errors) if risk_reward else "No risk/reward was computed.")
        )
        return out
    if capital is None or capital <= 0:
        out.reasons_infeasible.append(
            "No available capital was supplied, so feasibility cannot be assessed. The levels "
            "and the risk/reward above do not depend on capital."
        )
        return out

    entry = risk_reward.entry_used
    if entry is None or entry <= 0:
        out.reasons_infeasible.append("The entry price is not usable.")
        return out

    out.entry_price = entry
    out.entry_basis = risk_reward.entry_basis
    shares = int(capital // entry)
    if shares < 1:
        out.reasons_infeasible.append(
            f"One share costs Rs {entry:,.2f} against available capital of Rs {capital:,.2f}, "
            f"so this stock cannot be bought at all within the budget. That is a fact about "
            f"the share price, not a judgement on the stock."
        )
        return out

    out.shares = shares
    out.capital_used = round(shares * entry, 2)
    out.capital_unused = round(capital - out.capital_used, 2)
    out.utilisation_pct = round(out.capital_used / capital * 100.0, 2)
    # Share counts are whole numbers, so the remainder is always smaller than one
    # share - the point worth making is that it is left alone.
    if out.capital_unused > 0 and out.capital_unused >= capital * 0.01:
        out.notes.append(
            f"Rs {out.capital_unused:,.2f} ({100.0 - out.utilisation_pct:.1f}% of capital) is "
            f"left unused because shares are whole numbers. The count is not raised to consume "
            f"the budget, and it is not sized to a risk budget either - position sizing is a "
            f"risk decision and belongs to Phase 7."
        )

    # --- risk ---------------------------------------------------------------
    if risk_reward.risk_per_share is not None:
        out.risk_per_share = risk_reward.risk_per_share
        out.total_risk = round(shares * risk_reward.risk_per_share, 2)
        out.total_risk_pct_of_capital = round(out.total_risk / capital * 100.0, 2)
        if max_acceptable_loss is not None:
            out.within_max_loss = out.total_risk <= max_acceptable_loss
            if not out.within_max_loss:
                out.notes.append(
                    f"The gross loss at the stop, Rs {out.total_risk:,.2f}, exceeds the stated "
                    f"maximum acceptable loss of Rs {max_acceptable_loss:,.2f}. Fewer shares "
                    f"would bring it inside that limit; sizing to a risk budget is Phase 7."
                )

    # --- outcomes ------------------------------------------------------------
    buy_value = out.capital_used

    def outcome(label: str, price: Optional[float], assumption: str) -> Optional[Outcome]:
        if price is None:
            return None
        item = Outcome(label=label, price=round(price, 2), assumption=assumption)
        item.proceeds = round(shares * price, 2)
        item.gross_pnl = round(item.proceeds - buy_value, 2)
        item.gross_pct_on_capital_used = round(item.gross_pnl / buy_value * 100.0, 2)
        item.gross_pct_on_total_capital = round(item.gross_pnl / capital * 100.0, 2)
        charges = estimate_charges(buy_value, item.proceeds, charge_rates, slippage_pct)
        item.estimated_charges = charges.total
        item.estimated_net_pnl = round(item.gross_pnl - charges.total, 2)
        item.estimated_net_pct_on_capital_used = round(
            item.estimated_net_pnl / buy_value * 100.0, 2
        )
        return item

    for label, price, assumption in (
        ("Stop reached", risk_reward.stop_loss,
         "assumes the stop is filled at the level, which a gap would not do"),
        ("Target 1 reached", risk_reward.target1,
         "assumes price reaches the first target; it is a level, not a prediction"),
        ("Target 2 reached", risk_reward.target2,
         "assumes price reaches the second target, which is further and less likely"),
    ):
        item = outcome(label, price, assumption)
        if item is not None:
            out.outcomes.append(item)

    # One representative charge estimate, at the first target.
    target = risk_reward.target1 or risk_reward.stop_loss
    out.charges = estimate_charges(
        buy_value, round(shares * target, 2) if target else buy_value, charge_rates, slippage_pct
    )
    out.feasible = True
    return out
