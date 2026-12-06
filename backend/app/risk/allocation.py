"""Capital allocation across candidates (section 7).

The engine decides how much capital, IF ANY, to put into each approved
opportunity. It is deliberately not a sort-by-score-and-divide: candidates are
ordered by a transparent blend of opportunity quality and risk/reward, then each
is sized against the REMAINING budget and the portfolio constraints as they
stand after the previous allocations, so correlation and sector caps bind across
the batch rather than being checked once.

It may allocate to one, to several, to a partial deployment, or to nobody. If no
candidate qualifies, cash is retained - never deployed just because it exists.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.risk.inputs import PortfolioState, TradeProposal
from app.risk.portfolio import calculate_portfolio_risk
from app.risk.profile import RiskProfile
from app.risk.sizing import PositionSizing, calculate_position_size


@dataclass
class Allocation:
    symbol: str
    approved: bool
    quantity: int = 0
    capital_allocated: float = 0.0
    planned_risk: float = 0.0
    limiting_constraint: Optional[str] = None
    rank: Optional[int] = None
    reason: str = ""


@dataclass
class CapitalAllocation:
    allocations: List[Allocation] = field(default_factory=list)
    total_allocated: float = 0.0
    cash_retained: float = 0.0
    positions_opened: int = 0
    deployed_before: float = 0.0
    risk_budget_before: float = 0.0
    risk_budget_after: float = 0.0
    notes: List[str] = field(default_factory=list)
    explanation: str = ""

    @property
    def any_allocated(self) -> bool:
        return self.positions_opened > 0


def _quality_rank(proposal: TradeProposal) -> float:
    """A transparent blend: opportunity quality first, then risk/reward."""
    score = proposal.opportunity_score if proposal.opportunity_score is not None else 0.0
    rr = proposal.risk_reward if proposal.risk_reward is not None else 0.0
    return score + min(rr, 5.0) * 4.0


def allocate_capital(
    proposals: List[TradeProposal],
    profile: RiskProfile,
    portfolio: Optional[PortfolioState] = None,
    sector_exposure: Optional[dict] = None,
    stock_exposure: Optional[dict] = None,
) -> CapitalAllocation:
    """Allocate across candidates against a running budget. May allocate none."""
    out = CapitalAllocation()
    portfolio = portfolio or PortfolioState()
    sector_exposure = dict(sector_exposure or {})
    stock_exposure = dict(stock_exposure or {})

    snapshot = calculate_portfolio_risk(portfolio, profile)
    out.deployed_before = snapshot.total_deployed
    out.risk_budget_before = snapshot.remaining_risk_capacity

    remaining_cash = min(profile.cash, max(0.0, profile.max_deployable_amount - snapshot.total_deployed))
    remaining_risk = snapshot.remaining_risk_capacity
    open_slots = max(0, profile.max_open_positions - len(portfolio.open_positions))

    ordered = sorted(proposals, key=_quality_rank, reverse=True)
    for rank, proposal in enumerate(ordered, start=1):
        if open_slots <= 0:
            out.allocations.append(Allocation(
                symbol=proposal.symbol, approved=False, rank=rank,
                reason=f"The {profile.max_open_positions}-position limit is already full.",
            ))
            continue

        sizing = calculate_position_size(
            proposal, profile, portfolio=portfolio,
            existing_sector_exposure=sector_exposure.get(proposal.sector or "unclassified", 0.0),
            existing_stock_exposure=stock_exposure.get(proposal.symbol, 0.0),
            remaining_portfolio_risk=remaining_risk,
        )
        # Clamp to the running cash budget (sizing already clamps to deployable).
        affordable = int(remaining_cash // proposal.entry_price) if proposal.entry_price > 0 else 0
        final = min(sizing.final_quantity, affordable)

        if final <= 0:
            out.allocations.append(Allocation(
                symbol=proposal.symbol, approved=False, rank=rank,
                limiting_constraint=sizing.limiting_constraint or "capital",
                reason=(
                    sizing.rejection_reason
                    or f"No capital or risk budget remained for {proposal.symbol}."
                ),
            ))
            continue

        capital = round(final * proposal.entry_price, 2)
        per_share = proposal.risk_per_share or 0.0
        planned_risk = round(final * per_share, 2)
        out.allocations.append(Allocation(
            symbol=proposal.symbol, approved=True, quantity=final, capital_allocated=capital,
            planned_risk=planned_risk, rank=rank,
            limiting_constraint=("running_budget" if final < sizing.final_quantity else sizing.limiting_constraint),
            reason=(
                f"Allocated {final} share(s), Rs {capital:,.2f}, planned risk Rs "
                f"{planned_risk:,.2f}. "
                + (
                    "Reduced by the remaining cash/risk budget."
                    if final < sizing.final_quantity else
                    f"Limited by {sizing.limiting_constraint}."
                )
            ),
        ))
        out.total_allocated = round(out.total_allocated + capital, 2)
        remaining_cash = round(remaining_cash - capital, 2)
        remaining_risk = round(max(0.0, remaining_risk - planned_risk), 2)
        sector_exposure[proposal.sector or "unclassified"] = (
            sector_exposure.get(proposal.sector or "unclassified", 0.0) + capital
        )
        stock_exposure[proposal.symbol] = stock_exposure.get(proposal.symbol, 0.0) + capital
        open_slots -= 1
        out.positions_opened += 1

    out.cash_retained = round(max(0.0, profile.cash - out.total_allocated), 2)
    out.risk_budget_after = remaining_risk

    if out.positions_opened == 0:
        out.explanation = (
            "No capital was allocated. "
            + (
                "No candidate cleared its risk and capital constraints, so cash is retained - "
                "which is a valid outcome, not a failure."
                if proposals else "No candidates were supplied."
            )
        )
    else:
        out.explanation = (
            f"Allocated Rs {out.total_allocated:,.2f} across {out.positions_opened} "
            f"position(s), retaining Rs {out.cash_retained:,.2f} in cash. Candidates were "
            f"ranked by opportunity quality and risk/reward, then each sized against the "
            f"budget remaining after the ones above it - so capital was not split evenly and "
            f"was not fully deployed just because it was available."
        )
    if out.cash_retained > 0 and out.positions_opened > 0:
        out.notes.append(
            f"Rs {out.cash_retained:,.2f} left in cash. The engine does not deploy the whole "
            f"budget by default - unused cash is a position too."
        )
    return out
