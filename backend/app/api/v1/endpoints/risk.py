"""Risk Management API (Phase 7, sections 16 and 17).

Thin wrappers over RiskService, which is callable without the API so the future
Orchestrator can use the risk engine directly. Risk has final authority: these
routes report what the engines decided, they never override a block.
"""

from typing import List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.api.v1.endpoints import _risk_convert as convert
from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.decision.scenarios import CHARGES_NOTE, DEFAULT_CHARGES
from app.risk.assessment import VERDICT_MEANING
from app.risk.inputs import EventInfo, LiquidityInfo, TradeProposal
from app.risk.profile import PRESETS, RISK_ACTIONS
from app.risk.sizing import CONSTRAINTS
from app.risk.stress import DEFAULT_STRESS_LEVELS
from app.schemas import risk as schema
from app.services.risk_service import RiskService

logger = get_logger(__name__)
router = APIRouter(prefix="/risk", tags=["risk"])


def get_risk_service() -> RiskService:
    return RiskService()


def fail(exc: Exception):
    if isinstance(exc, RateLimited):
        raise HTTPException(status_code=429, detail=str(exc))
    if isinstance(exc, DataUnavailable):
        raise HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc))
    logger.exception("Risk endpoint failed")
    raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


def _proposal(payload: schema.ProposalIn) -> TradeProposal:
    return TradeProposal(
        symbol=payload.symbol, entry_price=payload.entry_price, stop_loss=payload.stop_loss,
        target1=payload.target1, target2=payload.target2, direction=payload.direction,
        sector=payload.sector, requested_quantity=payload.requested_quantity,
        liquidity=LiquidityInfo(avg_traded_value_20d=payload.avg_traded_value_20d),
        event=EventInfo(days_to_event=payload.days_to_event),
        risk_reward=payload.risk_reward, opportunity_score=payload.opportunity_score,
        decision=payload.decision, name=payload.name,
    )


@router.get(
    "/capabilities", response_model=schema.RiskCapabilitiesOut,
    summary="Verdicts, presets, constraints and the documented charge model",
)
def capabilities(service: RiskService = Depends(get_risk_service)):
    return schema.RiskCapabilitiesOut(
        verdicts=dict(VERDICT_MEANING),
        presets=list(PRESETS),
        risk_actions=list(RISK_ACTIONS),
        sizing_constraints=list(CONSTRAINTS),
        default_stress_levels=dict(DEFAULT_STRESS_LEVELS),
        charge_rates=dict(DEFAULT_CHARGES),
        charges_note=CHARGES_NOTE,
        tools=[
            "get_profile", "update_profile", "portfolio_risk", "size_position",
            "assess_trade", "loss_limits", "drawdown", "allocate", "portfolio_stress",
        ],
        not_implemented=[
            "Live trade monitoring and automatic order placement (Phase 8)",
            "Backtesting and strategy research (Phase 9)",
            "Trading journal and self-improvement (Phase 10)",
            "Broker integration and real-money execution - never without explicit authorisation",
        ],
        persistence_available=service.persistence_available,
        note=(
            "Risk approval is not a prediction and does not mean a trade will be profitable. "
            "All defaults are configurable policies, not universal financial rules."
        ),
    )


@router.get("/profile", response_model=schema.RiskProfileOut, summary="Active risk profile")
def get_profile(service: RiskService = Depends(get_risk_service)):
    try:
        profile, persisted = service.get_profile()
        return convert.profile(profile, persisted)
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.put("/profile", response_model=schema.RiskProfileOut, summary="Update the risk profile")
def update_profile(
    payload: schema.RiskProfileUpdateIn = Body(...),
    service: RiskService = Depends(get_risk_service),
):
    try:
        changes = payload.model_dump(exclude_none=True)
        profile, persisted, errors = service.update_profile(changes)
        if errors:
            raise HTTPException(status_code=400, detail="; ".join(errors))
        return convert.profile(profile, persisted)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/portfolio", response_model=schema.PortfolioRiskOut, summary="Portfolio risk overview")
def portfolio(service: RiskService = Depends(get_risk_service)):
    try:
        return convert.portfolio(service.portfolio_risk())
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.post("/size", response_model=schema.PositionSizingOut, summary="Position sizing for a proposal")
def size(
    payload: schema.ProposalIn = Body(...),
    service: RiskService = Depends(get_risk_service),
):
    try:
        return convert.sizing(service.size_position(_proposal(payload)))
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.post("/assess", response_model=schema.RiskAssessmentOut, summary="Full risk assessment for a proposal")
def assess(
    payload: schema.ProposalIn = Body(...),
    service: RiskService = Depends(get_risk_service),
):
    try:
        return convert.assessment(service.assess_trade(_proposal(payload)))
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/assess/{symbol}", response_model=schema.RiskAssessmentOut,
    summary="Assess a Phase 6 trade plan for the symbol",
)
def assess_symbol(
    symbol: str,
    refresh: bool = Query(False),
    service: RiskService = Depends(get_risk_service),
):
    try:
        proposal = service.proposal_from_plan(symbol, refresh=refresh)
        if proposal is None:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Phase 6 produced no usable entry/stop for {symbol}, so there is nothing "
                    f"to risk-assess. Inspect /decision/plan/{symbol} first."
                ),
            )
        return convert.assessment(service.assess_trade(proposal))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/loss-limits", response_model=List[schema.LossLimitOut], summary="Daily and weekly loss limits")
def loss_limits(service: RiskService = Depends(get_risk_service)):
    try:
        return [convert.loss_limit(limit) for limit in service.loss_limits()]
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/drawdown", response_model=schema.DrawdownOut, summary="Drawdown status and action")
def drawdown(service: RiskService = Depends(get_risk_service)):
    try:
        return convert.drawdown(service.drawdown())
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.post("/allocate", response_model=schema.CapitalAllocationOut, summary="Allocate capital across candidates")
def allocate(
    payload: schema.AllocationIn = Body(...),
    service: RiskService = Depends(get_risk_service),
):
    try:
        proposals = [_proposal(p) for p in payload.proposals]
        return convert.allocation(service.allocate(proposals))
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/stress", response_model=schema.PortfolioStressOut, summary="Portfolio stress scenarios")
def stress(
    shock_pct: float = Query(10.0, gt=0, le=100),
    sector: Optional[str] = Query(None),
    service: RiskService = Depends(get_risk_service),
):
    try:
        return convert.portfolio_stress(service.portfolio_stress(shock_pct=shock_pct, sector=sector))
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise
