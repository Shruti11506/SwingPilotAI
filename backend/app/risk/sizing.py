"""Risk-per-trade and position sizing (sections 3 and 4).

Position size is the LOWEST quantity permitted by every applicable constraint,
not just the one the budget allows. Six constraints are evaluated - risk,
capital, portfolio risk, exposure, liquidity and event risk - each produces a
ceiling with a reason, and the final size is their minimum. If that minimum is
zero the result is a rejection with the binding constraint named.

All arithmetic is deterministic. No model is ever asked to size a position: a
share count is not a sentence to be completed.

The worked example from the brief is a unit test: capital 10,000, 1% risk,
entry 250, stop 240 -> risk/share 10 -> 100/10 = 10 shares -> 2,500 capital ->
100 planned loss.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.risk.charges import NetRisk, net_risk
from app.risk.inputs import PortfolioState, TradeProposal
from app.risk.profile import RiskProfile

#: Constraint keys, in evaluation order. The binding one is whichever gives the
#: smallest ceiling.
CONSTRAINTS = (
    "risk", "capital", "portfolio_risk", "stock_exposure",
    "sector_exposure", "liquidity", "event_risk",
)


@dataclass
class ConstraintCeiling:
    key: str
    label: str
    max_quantity: Optional[int]      # None -> not applicable / not limiting
    detail: str
    applied: bool = True


@dataclass
class RiskPerTrade:
    """Section 3's deterministic risk calculation for one proposal."""

    account_capital: float = 0.0
    available_capital: float = 0.0
    entry_price: float = 0.0
    stop_loss: float = 0.0
    risk_per_share: Optional[float] = None
    max_risk_amount: float = 0.0
    risk_pct_of_capital: float = 0.0
    quantity: int = 0
    capital_required: float = 0.0
    planned_loss: float = 0.0
    remaining_capital: float = 0.0
    estimated_charges: float = 0.0
    estimated_slippage: float = 0.0
    effective_risk: float = 0.0
    valid: bool = False
    errors: List[str] = field(default_factory=list)


@dataclass
class PositionSizing:
    """Section 4's full sizing result, with every ceiling and the binding one."""

    symbol: str
    requested_quantity: Optional[int] = None
    risk_quantity: Optional[int] = None
    capital_quantity: Optional[int] = None
    portfolio_quantity: Optional[int] = None
    exposure_quantity: Optional[int] = None
    liquidity_quantity: Optional[int] = None
    event_quantity: Optional[int] = None
    final_quantity: int = 0
    limiting_constraint: Optional[str] = None
    ceilings: List[ConstraintCeiling] = field(default_factory=list)
    capital_required: float = 0.0
    remaining_capital: float = 0.0
    planned_risk: float = 0.0
    estimated_charges: float = 0.0
    estimated_slippage: float = 0.0
    effective_risk: float = 0.0
    risk_pct_of_capital: Optional[float] = None
    net: Optional[NetRisk] = None
    approved: bool = False
    explanation: str = ""
    rejection_reason: Optional[str] = None
    calculated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# --------------------------------------------------------------------------- #
# Risk per trade (section 3)
# --------------------------------------------------------------------------- #
def calculate_risk_per_trade(
    proposal: TradeProposal,
    profile: RiskProfile,
    risk_amount_override: Optional[float] = None,
) -> RiskPerTrade:
    """Shares the risk budget allows, then the capital it needs. Deterministic."""
    out = RiskPerTrade(
        account_capital=profile.total_capital,
        available_capital=profile.cash,
        entry_price=proposal.entry_price,
        stop_loss=proposal.stop_loss,
    )
    per_share = proposal.risk_per_share
    if per_share is None or per_share <= 0:
        out.errors.append(
            f"For a {proposal.direction} trade the stop ({proposal.stop_loss}) is on the "
            f"wrong side of the entry ({proposal.entry_price}), so risk per share is not "
            f"defined. No size can be calculated."
        )
        return out
    if proposal.entry_price <= 0:
        out.errors.append("Entry price is not a usable price.")
        return out

    out.risk_per_share = per_share
    out.max_risk_amount = (
        round(risk_amount_override, 2)
        if risk_amount_override is not None
        else profile.max_risk_per_trade_amount
    )
    out.risk_pct_of_capital = round(out.max_risk_amount / profile.total_capital * 100.0, 3)

    quantity = int(out.max_risk_amount // per_share)
    out.quantity = max(0, quantity)
    out.capital_required = round(out.quantity * proposal.entry_price, 2)
    out.planned_loss = round(out.quantity * per_share, 2)
    out.remaining_capital = round(profile.cash - out.capital_required, 2)

    if out.quantity > 0:
        net = net_risk(
            out.quantity, proposal.entry_price, proposal.stop_loss,
            direction=proposal.direction,
            rates=profile.charge_rates, slippage_pct=profile.slippage_pct,
        )
        out.estimated_charges = net.charges_at_stop.total - net.estimated_slippage if net.charges_at_stop else 0.0
        out.estimated_slippage = net.estimated_slippage
        out.effective_risk = net.net_risk_at_stop
    out.valid = True
    return out


# --------------------------------------------------------------------------- #
# Position sizing (section 4)
# --------------------------------------------------------------------------- #
def _quantity_from_amount(amount: float, per_unit: float) -> Optional[int]:
    if per_unit <= 0:
        return None
    return max(0, int(amount // per_unit))


def calculate_position_size(
    proposal: TradeProposal,
    profile: RiskProfile,
    portfolio: Optional[PortfolioState] = None,
    risk_amount_override: Optional[float] = None,
    existing_sector_exposure: float = 0.0,
    existing_stock_exposure: float = 0.0,
    remaining_portfolio_risk: Optional[float] = None,
) -> PositionSizing:
    """The lowest quantity every applicable constraint permits. Never forces one."""
    out = PositionSizing(symbol=proposal.symbol, requested_quantity=proposal.requested_quantity)
    per_share = proposal.risk_per_share
    entry = proposal.entry_price

    if per_share is None or per_share <= 0 or entry <= 0:
        out.rejection_reason = (
            f"The levels are not usable: entry {entry}, stop {proposal.stop_loss}. Risk per "
            f"share is undefined, so no position can be sized."
        )
        out.explanation = out.rejection_reason
        return out

    ceilings: List[ConstraintCeiling] = []

    # 1. Risk constraint -----------------------------------------------------
    risk_amount = (
        round(risk_amount_override, 2)
        if risk_amount_override is not None
        else profile.max_risk_per_trade_amount
    )
    risk_qty = _quantity_from_amount(risk_amount, per_share)
    out.risk_quantity = risk_qty
    ceilings.append(ConstraintCeiling(
        "risk", "Max risk per trade", risk_qty,
        f"Rs {risk_amount:,.2f} risk budget / Rs {per_share:,.2f} a share = {risk_qty} share(s).",
    ))

    # 2. Capital constraint --------------------------------------------------
    deployable = profile.max_deployable_amount
    already_deployed = portfolio.total_deployed() if portfolio else profile.deployed_capital
    headroom = max(0.0, min(profile.cash, deployable - already_deployed))
    capital_qty = _quantity_from_amount(headroom, entry)
    out.capital_quantity = capital_qty
    ceilings.append(ConstraintCeiling(
        "capital", "Available capital & deployment cap", capital_qty,
        f"Rs {headroom:,.2f} deployable headroom / Rs {entry:,.2f} entry = {capital_qty} share(s).",
    ))

    # 3. Portfolio-risk constraint ------------------------------------------
    if remaining_portfolio_risk is None:
        remaining_portfolio_risk = profile.max_portfolio_risk_amount
    portfolio_qty = _quantity_from_amount(max(0.0, remaining_portfolio_risk), per_share)
    out.portfolio_quantity = portfolio_qty
    ceilings.append(ConstraintCeiling(
        "portfolio_risk", "Remaining portfolio risk capacity", portfolio_qty,
        f"Rs {remaining_portfolio_risk:,.2f} remaining portfolio-risk budget / Rs "
        f"{per_share:,.2f} a share = {portfolio_qty} share(s).",
    ))

    # 4. Exposure constraint (stock, then sector) ---------------------------
    stock_headroom = max(0.0, profile.max_stock_exposure_amount - existing_stock_exposure)
    stock_qty = _quantity_from_amount(stock_headroom, entry)
    sector_headroom = max(0.0, profile.max_sector_exposure_amount - existing_sector_exposure)
    sector_qty = _quantity_from_amount(sector_headroom, entry)
    out.exposure_quantity = (
        min(stock_qty, sector_qty) if stock_qty is not None and sector_qty is not None else None
    )
    ceilings.append(ConstraintCeiling(
        "stock_exposure", "Single-stock concentration", stock_qty,
        f"Rs {stock_headroom:,.2f} stock-exposure headroom / Rs {entry:,.2f} = {stock_qty} share(s).",
    ))
    ceilings.append(ConstraintCeiling(
        "sector_exposure", "Sector concentration", sector_qty,
        f"Rs {sector_headroom:,.2f} sector-exposure headroom / Rs {entry:,.2f} = {sector_qty} share(s)."
        + ("" if proposal.sector else " (sector unknown; limit applied to the unclassified bucket)"),
    ))

    # 5. Liquidity constraint ------------------------------------------------
    liquidity = proposal.liquidity
    if liquidity.avg_traded_value_20d is None:
        out.liquidity_quantity = None
        ceilings.append(ConstraintCeiling(
            "liquidity", "Liquidity", None,
            liquidity.unavailable_reason
            or "20-day average traded value unavailable, so no liquidity ceiling is applied.",
            applied=False,
        ))
    else:
        max_position_value = liquidity.avg_traded_value_20d * profile.max_position_vs_adv_pct / 100.0
        liq_qty = _quantity_from_amount(max_position_value, entry)
        out.liquidity_quantity = liq_qty
        ceilings.append(ConstraintCeiling(
            "liquidity", "Liquidity", liq_qty,
            f"Position capped at {profile.max_position_vs_adv_pct:.0f}% of Rs "
            f"{liquidity.avg_traded_value_20d:,.0f} daily traded value = {liq_qty} share(s).",
        ))

    # 6. Event-risk constraint ----------------------------------------------
    event = proposal.event
    if event.days_to_event is not None and 0 <= event.days_to_event <= profile.event_risk_days:
        if profile.event_risk_size_factor <= 0:
            out.event_quantity = 0
            ceilings.append(ConstraintCeiling(
                "event_risk", "Event risk", 0,
                f"{event.title or 'A high-impact event'} is {event.days_to_event} day(s) away "
                f"and the active policy rejects new size into it.",
            ))
        else:
            # Scale the risk-based ceiling; event risk never increases size.
            scaled = int((risk_qty or 0) * profile.event_risk_size_factor)
            out.event_quantity = scaled
            ceilings.append(ConstraintCeiling(
                "event_risk", "Event risk", scaled,
                f"{event.title or 'A high-impact event'} is {event.days_to_event} day(s) away; "
                f"policy scales size to {profile.event_risk_size_factor:.0%} = {scaled} share(s).",
            ))
    else:
        ceilings.append(ConstraintCeiling(
            "event_risk", "Event risk", None,
            "No high-impact event inside the policy window." if not event.unavailable
            else "Event calendar unavailable, so no event-risk reduction is applied.",
            applied=False,
        ))

    out.ceilings = ceilings

    # Final size = minimum of applied ceilings (None = not limiting) ---------
    applied = [(c.key, c.max_quantity) for c in ceilings if c.applied and c.max_quantity is not None]
    if not applied:
        out.rejection_reason = "No constraint could produce a ceiling, so no size was computed."
        out.explanation = out.rejection_reason
        return out

    binding_key, final = min(applied, key=lambda kv: kv[1])
    if proposal.requested_quantity is not None and proposal.requested_quantity < final:
        final = proposal.requested_quantity
        binding_key = "requested"
    out.final_quantity = max(0, final)
    out.limiting_constraint = binding_key

    if out.final_quantity <= 0:
        binding = next((c for c in ceilings if c.key == binding_key), None)
        out.rejection_reason = (
            f"Permitted size is zero. Binding constraint: "
            f"{binding.label if binding else binding_key} - "
            f"{binding.detail if binding else 'no capacity'}"
        )
        out.explanation = out.rejection_reason
        return out

    out.capital_required = round(out.final_quantity * entry, 2)
    out.remaining_capital = round(profile.cash - out.capital_required, 2)
    out.planned_risk = round(out.final_quantity * per_share, 2)
    out.risk_pct_of_capital = round(out.planned_risk / profile.total_capital * 100.0, 3)
    net = net_risk(
        out.final_quantity, entry, proposal.stop_loss, proposal.target1, proposal.target2,
        direction=proposal.direction, rates=profile.charge_rates, slippage_pct=profile.slippage_pct,
    )
    out.net = net
    out.estimated_charges = round(
        (net.charges_at_stop.total - net.estimated_slippage) if net.charges_at_stop else 0.0, 2
    )
    out.estimated_slippage = net.estimated_slippage
    out.effective_risk = net.net_risk_at_stop
    out.approved = True

    binding = next((c for c in ceilings if c.key == binding_key), None)
    out.explanation = (
        f"Approved {out.final_quantity} share(s), limited by "
        f"{binding.label if binding else binding_key}. Capital Rs {out.capital_required:,.2f}, "
        f"planned risk Rs {out.planned_risk:,.2f} ({out.risk_pct_of_capital:.2f}% of capital), "
        f"effective risk after estimated costs Rs {out.effective_risk:,.2f}."
    )
    return out
