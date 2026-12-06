"""Dataclass -> schema conversion for the Phase 7 risk API."""

from typing import Optional

from app.risk.allocation import CapitalAllocation
from app.risk.assessment import RiskAssessment
from app.risk.charges import NetRisk
from app.risk.drawdown import Drawdown
from app.risk.limits import LossLimit
from app.risk.portfolio import PortfolioRisk
from app.risk.profile import RiskProfile
from app.risk.sizing import PositionSizing
from app.risk.stress import PortfolioStress, TradeStress
from app.schemas import risk as schema


def profile(value: RiskProfile, persisted: bool = False) -> schema.RiskProfileOut:
    return schema.RiskProfileOut(
        name=value.name, preset=value.preset,
        total_capital=value.total_capital, deployed_capital=value.deployed_capital,
        available_cash=value.cash,
        max_risk_per_trade_pct=value.max_risk_per_trade_pct, min_risk_reward=value.min_risk_reward,
        max_portfolio_risk_pct=value.max_portfolio_risk_pct,
        max_capital_deployment_pct=value.max_capital_deployment_pct,
        max_open_positions=value.max_open_positions,
        max_positions_per_sector=value.max_positions_per_sector,
        max_stock_exposure_pct=value.max_stock_exposure_pct,
        max_sector_exposure_pct=value.max_sector_exposure_pct,
        max_correlated_group_exposure_pct=value.max_correlated_group_exposure_pct,
        restrict_correlated_exposure=value.restrict_correlated_exposure,
        max_daily_loss_pct=value.max_daily_loss_pct, max_weekly_loss_pct=value.max_weekly_loss_pct,
        max_drawdown_pct=value.max_drawdown_pct,
        include_unrealized_in_loss_limits=value.include_unrealized_in_loss_limits,
        drawdown_caution_pct=value.drawdown_caution_pct,
        drawdown_reduced_risk_pct=value.drawdown_reduced_risk_pct,
        drawdown_block_pct=value.drawdown_block_pct,
        reduced_risk_factor=value.reduced_risk_factor,
        reduce_risk_after_consecutive_losses=value.reduce_risk_after_consecutive_losses,
        consecutive_loss_risk_factor=value.consecutive_loss_risk_factor,
        slippage_pct=value.slippage_pct, min_avg_traded_value=value.min_avg_traded_value,
        max_position_vs_adv_pct=value.max_position_vs_adv_pct,
        event_risk_days=value.event_risk_days, event_risk_size_factor=value.event_risk_size_factor,
        horizon=value.horizon, prohibit_averaging_down=value.prohibit_averaging_down,
        max_risk_per_trade_amount=value.max_risk_per_trade_amount,
        max_portfolio_risk_amount=value.max_portfolio_risk_amount,
        max_deployable_amount=value.max_deployable_amount,
        persisted=persisted,
        note=(
            "Loaded from persistent storage."
            if persisted else
            "Defaults are configurable risk policies, not universally optimal parameters, and "
            "no database is active, so changes will not persist a restart."
        ),
    )


def _net(value: Optional[NetRisk]) -> Optional[schema.NetRiskOut]:
    if value is None:
        return None
    return schema.NetRiskOut(
        quantity=value.quantity, capital_required=value.capital_required,
        gross_risk=value.gross_risk,
        estimated_entry_charges=value.estimated_entry_charges,
        estimated_exit_charges_at_stop=value.estimated_exit_charges_at_stop,
        estimated_slippage=value.estimated_slippage, net_risk_at_stop=value.net_risk_at_stop,
        target1_gross_reward=value.target1_gross_reward,
        target1_net_reward=value.target1_net_reward,
        target2_gross_reward=value.target2_gross_reward,
        target2_net_reward=value.target2_net_reward,
        break_even_price=value.break_even_price, note=value.note, estimated=value.estimated,
    )


def sizing(value: PositionSizing) -> schema.PositionSizingOut:
    return schema.PositionSizingOut(
        symbol=value.symbol, requested_quantity=value.requested_quantity,
        risk_quantity=value.risk_quantity, capital_quantity=value.capital_quantity,
        portfolio_quantity=value.portfolio_quantity, exposure_quantity=value.exposure_quantity,
        liquidity_quantity=value.liquidity_quantity, event_quantity=value.event_quantity,
        final_quantity=value.final_quantity, limiting_constraint=value.limiting_constraint,
        ceilings=[
            schema.ConstraintCeilingOut(
                key=c.key, label=c.label, max_quantity=c.max_quantity,
                detail=c.detail, applied=c.applied,
            )
            for c in value.ceilings
        ],
        capital_required=value.capital_required, remaining_capital=value.remaining_capital,
        planned_risk=value.planned_risk, estimated_charges=value.estimated_charges,
        estimated_slippage=value.estimated_slippage, effective_risk=value.effective_risk,
        risk_pct_of_capital=value.risk_pct_of_capital, net=_net(value.net),
        approved=value.approved, explanation=value.explanation,
        rejection_reason=value.rejection_reason,
    )


def portfolio(value: PortfolioRisk) -> schema.PortfolioRiskOut:
    return schema.PortfolioRiskOut(
        total_capital=value.total_capital, total_market_value=value.total_market_value,
        total_deployed=value.total_deployed, available_cash=value.available_cash,
        deployment_pct=value.deployment_pct, total_exposure_pct=value.total_exposure_pct,
        total_planned_risk=value.total_planned_risk, portfolio_risk_pct=value.portfolio_risk_pct,
        remaining_risk_capacity=value.remaining_risk_capacity,
        total_unrealized=value.total_unrealized, total_gap_risk=value.total_gap_risk,
        position_count=value.position_count,
        positions=[
            schema.PositionRiskOut(
                symbol=p.symbol, quantity=p.quantity, entry_price=p.entry_price,
                current_price=p.current_price, stop_loss=p.stop_loss, sector=p.sector,
                capital_deployed=p.capital_deployed, market_value=p.market_value,
                unrealized_pnl=p.unrealized_pnl, original_risk=p.original_risk,
                current_risk_at_stop=p.current_risk_at_stop,
                risk_pct_of_capital=p.risk_pct_of_capital, exposure_pct=p.exposure_pct,
                stop_breached=p.stop_breached, gap_risk=p.gap_risk, status=p.status, note=p.note,
            )
            for p in value.positions
        ],
        stock_exposure=[_bucket(b) for b in value.stock_exposure],
        sector_exposure=[_bucket(b) for b in value.sector_exposure],
        warnings=list(value.warnings), breaches=list(value.breaches), notes=list(value.notes),
    )


def _bucket(b) -> schema.ExposureBucketOut:
    return schema.ExposureBucketOut(
        key=b.key, capital=b.capital, risk=b.risk, exposure_pct=b.exposure_pct,
        position_count=b.position_count, over_limit=b.over_limit, limit_pct=b.limit_pct,
    )


def _stress(value: Optional[TradeStress]) -> Optional[schema.TradeStressOut]:
    if value is None:
        return None
    return schema.TradeStressOut(
        symbol=value.symbol, quantity=value.quantity, entry_price=value.entry_price,
        stop_loss=value.stop_loss, planned_risk=value.planned_risk,
        outcomes=[
            schema.StressOutcomeOut(
                scenario=o.scenario, adverse_move_pct=o.adverse_move_pct,
                exit_price=o.exit_price, gross_loss=o.gross_loss,
                estimated_net_loss=o.estimated_net_loss,
                loss_pct_of_capital=o.loss_pct_of_capital, note=o.note,
            )
            for o in value.outcomes
        ],
        disclaimer=value.disclaimer,
    )


def assessment(value: RiskAssessment) -> schema.RiskAssessmentOut:
    from app.risk.assessment import VERDICT_MEANING

    return schema.RiskAssessmentOut(
        symbol=value.symbol, name=value.name, verdict=value.verdict,
        verdict_meaning=value.verdict_meaning, approved_quantity=value.approved_quantity,
        requested_quantity=value.requested_quantity, limiting_constraint=value.limiting_constraint,
        capital_required=value.capital_required, planned_risk=value.planned_risk,
        risk_pct_of_capital=value.risk_pct_of_capital, effective_risk=value.effective_risk,
        risk_reward=value.risk_reward, meets_min_risk_reward=value.meets_min_risk_reward,
        checks=[
            schema.RiskCheckOut(
                key=c.key, label=c.label, passed=c.passed, detail=c.detail, severity=c.severity
            )
            for c in value.checks
        ],
        blocking_reasons=list(value.blocking_reasons), warnings=list(value.warnings),
        applied_constraints=list(value.applied_constraints),
        sizing=sizing(value.sizing) if value.sizing else None,
        net=_net(value.net), stress=_stress(value.stress),
        portfolio_risk_pct_before=value.portfolio_risk_pct_before,
        portfolio_risk_pct_after=value.portfolio_risk_pct_after,
        remaining_risk_capacity=value.remaining_risk_capacity,
        drawdown_action=value.drawdown_action, phase6_decision=value.phase6_decision,
        explanation=value.explanation, notice=value.notice, verdicts=dict(VERDICT_MEANING),
    )


def loss_limit(value: LossLimit) -> schema.LossLimitOut:
    return schema.LossLimitOut(
        period=value.period, window_start=value.window_start, window_end=value.window_end,
        realized_pnl=value.realized_pnl, unrealized_pnl=value.unrealized_pnl,
        loss_so_far=value.loss_so_far, limit_amount=value.limit_amount,
        utilization_pct=value.utilization_pct, remaining_capacity=value.remaining_capacity,
        state=value.state, includes_unrealized=value.includes_unrealized,
        blocks_new_positions=value.blocks_new_positions, reason=value.reason,
    )


def drawdown(value: Drawdown) -> schema.DrawdownOut:
    return schema.DrawdownOut(
        initial_capital=value.initial_capital, current_equity=value.current_equity,
        peak_equity=value.peak_equity, drawdown_amount=value.drawdown_amount,
        drawdown_pct=value.drawdown_pct, max_drawdown_pct=value.max_drawdown_pct,
        recovered=value.recovered, action=value.action, risk_factor=value.risk_factor,
        blocks_new_positions=value.blocks_new_positions, reason=value.reason,
        data_available=value.data_available, note=value.note,
    )


def allocation(value: CapitalAllocation) -> schema.CapitalAllocationOut:
    return schema.CapitalAllocationOut(
        allocations=[
            schema.AllocationOut(
                symbol=a.symbol, approved=a.approved, quantity=a.quantity,
                capital_allocated=a.capital_allocated, planned_risk=a.planned_risk,
                limiting_constraint=a.limiting_constraint, rank=a.rank, reason=a.reason,
            )
            for a in value.allocations
        ],
        total_allocated=value.total_allocated, cash_retained=value.cash_retained,
        positions_opened=value.positions_opened, risk_budget_before=value.risk_budget_before,
        risk_budget_after=value.risk_budget_after, notes=list(value.notes),
        explanation=value.explanation,
    )


def portfolio_stress(value: PortfolioStress) -> schema.PortfolioStressOut:
    return schema.PortfolioStressOut(
        total_capital=value.total_capital,
        scenarios=[
            schema.PortfolioStressScenarioOut(
                name=s.name, description=s.description, total_loss=s.total_loss,
                loss_pct_of_capital=s.loss_pct_of_capital, resulting_equity=s.resulting_equity,
                affected_positions=s.affected_positions, note=s.note,
            )
            for s in value.scenarios
        ],
        disclaimer=value.disclaimer, limitations=list(value.limitations),
    )
