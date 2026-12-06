"""Risk-adjusted trade validation and the decision flow (sections 13 and 15).

This is the capstone: it runs the twenty-one-step flow from the brief, in order,
and returns one of five verdicts. Phase 6 may call a setup STRONG_CANDIDATE;
this engine independently decides whether it is financially permissible under
the active risk policy, and the risk policy has FINAL AUTHORITY - a portfolio
limit is never bypassed because Phase 6 liked the chart.

    APPROVED              sized, within every limit.
    APPROVED_REDUCED_SIZE permitted, but at a smaller size than requested.
    WARNING               permitted, with concentration/correlation caveats.
    REJECTED              a trade-level problem: bad levels, zero size, poor R:R.
    BLOCKED_BY_RISK_LIMIT a hard portfolio/loss/drawdown limit forbids it.

Risk approval never means the trade will be profitable.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence

from app.risk.charges import NetRisk
from app.risk.correlation import CorrelationRisk, calculate_correlation_risk
from app.risk.drawdown import Drawdown, evaluate_drawdown
from app.risk.inputs import PortfolioState, Position, TradeProposal
from app.risk.limits import LossLimit, evaluate_loss_limits, trading_blocked_by_losses
from app.risk.portfolio import PortfolioRisk, calculate_portfolio_risk, exposure_for
from app.risk.profile import RiskProfile
from app.risk.sizing import PositionSizing, calculate_position_size
from app.risk.stress import TradeStress, stress_trade

VERDICTS = (
    "APPROVED", "APPROVED_REDUCED_SIZE", "WARNING", "REJECTED", "BLOCKED_BY_RISK_LIMIT",
)

VERDICT_MEANING = {
    "APPROVED": "Sized and within every configured risk limit.",
    "APPROVED_REDUCED_SIZE": "Permitted, but at a smaller size than requested or than the "
                             "risk budget alone would allow.",
    "WARNING": "Permitted, but with concentration or correlation caveats worth heeding.",
    "REJECTED": "A trade-level problem prevents a position: unusable levels, zero permitted "
                "size, or risk/reward below the policy minimum.",
    "BLOCKED_BY_RISK_LIMIT": "A hard portfolio, loss or drawdown limit forbids any new "
                             "position right now, whatever the setup looks like.",
}

NOTICE = (
    "An independent risk assessment under the active risk policy. Risk approval is not a "
    "prediction and does not mean the trade will be profitable; it means the trade is "
    "financially permissible under the configured limits."
)


@dataclass
class RiskCheck:
    key: str
    label: str
    passed: bool
    detail: str
    severity: str = "info"            # info | warning | blocking


@dataclass
class RiskAssessment:
    symbol: str
    name: Optional[str] = None
    verdict: str = "REJECTED"
    verdict_meaning: str = ""
    approved_quantity: int = 0
    requested_quantity: Optional[int] = None
    limiting_constraint: Optional[str] = None
    capital_required: float = 0.0
    planned_risk: float = 0.0
    risk_pct_of_capital: Optional[float] = None
    effective_risk: float = 0.0
    risk_reward: Optional[float] = None
    meets_min_risk_reward: Optional[bool] = None

    checks: List[RiskCheck] = field(default_factory=list)
    blocking_reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    applied_constraints: List[str] = field(default_factory=list)

    sizing: Optional[PositionSizing] = None
    net: Optional[NetRisk] = None
    stress: Optional[TradeStress] = None
    portfolio_risk_pct_before: Optional[float] = None
    portfolio_risk_pct_after: Optional[float] = None
    remaining_risk_capacity: Optional[float] = None
    drawdown_action: Optional[str] = None

    phase6_decision: Optional[str] = None
    explanation: str = ""
    notice: str = NOTICE
    assessed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def approved(self) -> bool:
        return self.verdict in ("APPROVED", "APPROVED_REDUCED_SIZE", "WARNING")


def evaluate_trade_risk(
    proposal: TradeProposal,
    profile: RiskProfile,
    portfolio: Optional[PortfolioState] = None,
    returns: Optional[Dict[str, Sequence[float]]] = None,
    today: Optional[date] = None,
) -> RiskAssessment:
    """Run the full risk flow for one proposed trade. Risk has final authority."""
    portfolio = portfolio or PortfolioState()
    out = RiskAssessment(
        symbol=proposal.symbol, name=proposal.name,
        requested_quantity=proposal.requested_quantity,
        risk_reward=proposal.risk_reward, phase6_decision=proposal.decision,
    )
    check = out.checks.append

    # Step 2: validate the trade-plan data ----------------------------------
    per_share = proposal.risk_per_share
    if per_share is None or per_share <= 0 or proposal.entry_price <= 0:
        check(RiskCheck(
            "levels", "Trade levels", False,
            f"Entry {proposal.entry_price}, stop {proposal.stop_loss}: risk per share is "
            f"undefined, so the trade cannot be sized.", "blocking",
        ))
        out.verdict = "REJECTED"
        out.verdict_meaning = VERDICT_MEANING[out.verdict]
        out.blocking_reasons.append("Unusable entry/stop levels.")
        out.explanation = "Rejected: the entry and stop do not define a usable risk per share."
        return out
    check(RiskCheck("levels", "Trade levels", True, f"Risk per share Rs {per_share:,.2f}."))

    # Step 13: risk/reward gate (policy minimum) ----------------------------
    if proposal.risk_reward is not None:
        out.meets_min_risk_reward = proposal.risk_reward >= profile.min_risk_reward
        check(RiskCheck(
            "risk_reward", "Minimum risk/reward",
            bool(out.meets_min_risk_reward),
            f"Risk/reward {proposal.risk_reward:.2f}:1 vs policy minimum "
            f"{profile.min_risk_reward:.1f}:1.",
            "info" if out.meets_min_risk_reward else "blocking",
        ))
        if not out.meets_min_risk_reward:
            out.verdict = "REJECTED"
            out.verdict_meaning = VERDICT_MEANING[out.verdict]
            out.blocking_reasons.append(
                f"Risk/reward {proposal.risk_reward:.2f}:1 is below the policy minimum "
                f"{profile.min_risk_reward:.1f}:1."
            )
            out.explanation = "Rejected: risk/reward is below the policy minimum."
            return out

    # Steps 3-6: profile, capital, positions, portfolio risk ----------------
    portfolio_risk = calculate_portfolio_risk(portfolio, profile)
    out.portfolio_risk_pct_before = portfolio_risk.portfolio_risk_pct
    out.remaining_risk_capacity = portfolio_risk.remaining_risk_capacity

    # Steps 15-17: hard portfolio-level blocks (these have final authority) --
    hard_blocks: List[RiskCheck] = []

    loss_limits = evaluate_loss_limits(portfolio, profile, today=today)
    blocking_loss = trading_blocked_by_losses(loss_limits)
    if blocking_loss is not None:
        hard_blocks.append(RiskCheck(
            "loss_limit", f"{blocking_loss.period.capitalize()} loss limit", False,
            blocking_loss.reason, "blocking",
        ))

    drawdown = evaluate_drawdown(portfolio, profile)
    out.drawdown_action = drawdown.action
    if drawdown.blocks_new_positions:
        hard_blocks.append(RiskCheck(
            "drawdown", "Drawdown limit", False, drawdown.reason, "blocking",
        ))

    if portfolio_risk.portfolio_risk_pct >= profile.max_portfolio_risk_pct:
        hard_blocks.append(RiskCheck(
            "portfolio_risk", "Portfolio risk limit", False,
            f"Portfolio planned risk is already {portfolio_risk.portfolio_risk_pct:.2f}% of "
            f"capital, at or above the {profile.max_portfolio_risk_pct:.1f}% limit. No new "
            f"risk can be added.", "blocking",
        ))

    if len(portfolio.open_positions) >= profile.max_open_positions:
        hard_blocks.append(RiskCheck(
            "position_count", "Open-position limit", False,
            f"{len(portfolio.open_positions)} positions are open, at the "
            f"{profile.max_open_positions}-position limit.", "blocking",
        ))

    if hard_blocks:
        out.checks.extend(hard_blocks)
        out.verdict = "BLOCKED_BY_RISK_LIMIT"
        out.verdict_meaning = VERDICT_MEANING[out.verdict]
        out.blocking_reasons = [b.detail for b in hard_blocks]
        out.applied_constraints = [b.key for b in hard_blocks]
        out.explanation = (
            "Blocked by a hard risk limit, regardless of how attractive Phase 6 found the "
            "setup: " + " ".join(b.label for b in hard_blocks) + "."
        )
        return out

    # Step 8-14: size against every constraint, with drawdown-scaled risk ----
    risk_budget = profile.max_risk_per_trade_amount * drawdown.risk_factor
    if profile.reduce_risk_after_consecutive_losses is not None:
        streak = _consecutive_losses(portfolio)
        if streak >= profile.reduce_risk_after_consecutive_losses:
            risk_budget *= profile.consecutive_loss_risk_factor
            out.warnings.append(
                f"{streak} consecutive losing trades; per-trade risk scaled by "
                f"{profile.consecutive_loss_risk_factor:.0%} per policy."
            )
    exposure = exposure_for(portfolio, profile, proposal.symbol, proposal.sector)
    sizing = calculate_position_size(
        proposal, profile, portfolio=portfolio,
        risk_amount_override=round(risk_budget, 2),
        existing_sector_exposure=exposure["sector"],
        existing_stock_exposure=exposure["stock"],
        remaining_portfolio_risk=portfolio_risk.remaining_risk_capacity,
    )
    out.sizing = sizing
    out.limiting_constraint = sizing.limiting_constraint
    out.applied_constraints = [c.key for c in sizing.ceilings if c.applied]

    if not sizing.approved or sizing.final_quantity <= 0:
        out.verdict = (
            "BLOCKED_BY_RISK_LIMIT"
            if sizing.limiting_constraint in ("portfolio_risk", "event_risk")
            else "REJECTED"
        )
        out.verdict_meaning = VERDICT_MEANING[out.verdict]
        out.blocking_reasons.append(sizing.rejection_reason or "Permitted size is zero.")
        check(RiskCheck(
            "sizing", "Position sizing", False,
            sizing.rejection_reason or "Permitted size is zero.", "blocking",
        ))
        out.explanation = sizing.rejection_reason or "Rejected: no permissible size."
        return out

    out.approved_quantity = sizing.final_quantity
    out.capital_required = sizing.capital_required
    out.planned_risk = sizing.planned_risk
    out.risk_pct_of_capital = sizing.risk_pct_of_capital
    out.effective_risk = sizing.effective_risk
    out.net = sizing.net
    check(RiskCheck(
        "sizing", "Position sizing", True,
        f"{sizing.final_quantity} share(s), limited by {sizing.limiting_constraint}.",
    ))

    # Step 10-12: exposure, concentration, correlation (warnings, not blocks) -
    new_stock_exposure = exposure["stock"] + sizing.capital_required
    if new_stock_exposure > profile.max_stock_exposure_amount + 0.01:
        out.warnings.append(
            f"Even at the sized quantity, {proposal.symbol} exposure would reach "
            f"Rs {new_stock_exposure:,.0f}, near the stock-concentration limit."
        )
    correlation = calculate_correlation_risk(
        portfolio, profile,
        returns=returns,
        candidate=Position(
            symbol=proposal.symbol, quantity=sizing.final_quantity,
            entry_price=proposal.entry_price, sector=proposal.sector,
        ),
    )
    for warning in correlation.warnings:
        out.warnings.append(warning)
    for limitation in correlation.limitations:
        if "could not be computed" in limitation:
            out.warnings.append("Correlation could not be measured from returns; "
                                "sector grouping was used as a proxy.")
    check(RiskCheck(
        "correlation", "Correlation risk",
        not any(g.over_limit for g in correlation.groups),
        ("A correlated group is over its exposure limit." if any(g.over_limit for g in correlation.groups)
         else "No correlated group is over its limit."),
        "warning" if any(g.over_limit for g in correlation.groups) else "info",
    ))

    # Step 18: stress estimate -----------------------------------------------
    out.stress = stress_trade(
        proposal.symbol, sizing.final_quantity, proposal.entry_price, proposal.stop_loss,
        profile, direction=proposal.direction,
    )

    # Portfolio risk after this trade ---------------------------------------
    out.portfolio_risk_pct_after = round(
        portfolio_risk.portfolio_risk_pct + (sizing.planned_risk / profile.total_capital * 100.0),
        3,
    )

    # Step 21: final verdict -------------------------------------------------
    reduced = (
        proposal.requested_quantity is not None
        and sizing.final_quantity < proposal.requested_quantity
    ) or sizing.limiting_constraint not in ("risk", "requested")

    if out.warnings:
        out.verdict = "WARNING"
    elif reduced:
        out.verdict = "APPROVED_REDUCED_SIZE"
    else:
        out.verdict = "APPROVED"
    out.verdict_meaning = VERDICT_MEANING[out.verdict]
    out.explanation = (
        f"{out.verdict}: {sizing.final_quantity} share(s) permitted, limited by "
        f"{sizing.limiting_constraint}. Planned risk Rs {sizing.planned_risk:,.2f} "
        f"({sizing.risk_pct_of_capital:.2f}% of capital); portfolio risk would move from "
        f"{out.portfolio_risk_pct_before:.2f}% to {out.portfolio_risk_pct_after:.2f}%."
        + (f" Caveats: {len(out.warnings)}." if out.warnings else "")
    )
    return out


def _consecutive_losses(portfolio: PortfolioState) -> int:
    trades = sorted(portfolio.closed_trades, key=lambda t: t.closed_at)
    streak = 0
    for trade in reversed(trades):
        if trade.realized_pnl < 0:
            streak += 1
        else:
            break
    return streak
