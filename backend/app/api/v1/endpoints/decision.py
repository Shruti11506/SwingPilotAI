"""Trade Setup & Decision API (Phase 6, sections 10, 13 and 14).

Every route is a thin wrapper over DecisionService, which is callable without
the API at all - that is what keeps the future Orchestrator independent of the
frontend.
"""

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.api.v1.endpoints import _decision_convert as convert
from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.decision.classify import STATUS_MEANING
from app.decision.decision import DEFINITIONS
from app.decision.inputs import UserPreferences
from app.decision.opportunity import WEIGHTS as OPPORTUNITY_WEIGHTS
from app.decision.riskreward import MIN_RISK_REWARD_BY_PREFERENCE, calculate_risk_reward
from app.decision.scenarios import CHARGES_NOTE, DEFAULT_CHARGES
from app.decision.signals import METHODOLOGY, WEIGHTS as SIGNAL_WEIGHTS
from app.schemas import decision as schema
from app.services.decision_service import DecisionService

logger = get_logger(__name__)
router = APIRouter(prefix="/decision", tags=["decision"])


def get_decision_service() -> DecisionService:
    return DecisionService()


def fail(exc: Exception):
    """Same failure contract as every other phase."""
    if isinstance(exc, RateLimited):
        raise HTTPException(
            status_code=429,
            detail=(
                f"The data provider is rate limiting us ({exc}). No decision is returned "
                f"rather than one built on partial data."
            ),
        )
    if isinstance(exc, DataUnavailable):
        raise HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc))
    logger.exception("Decision endpoint failed")
    raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


def _preferences(payload: Optional[schema.PreferencesIn]) -> UserPreferences:
    if payload is None:
        return UserPreferences()
    return UserPreferences(
        capital=payload.capital,
        horizon=payload.horizon,
        risk_preference=payload.risk_preference,
        max_positions=payload.max_positions,
        preferred_sectors=list(payload.preferred_sectors),
        excluded_symbols=list(payload.excluded_symbols),
        existing_positions=list(payload.existing_positions),
        max_acceptable_loss=payload.max_acceptable_loss,
    )


@router.get(
    "/capabilities", response_model=schema.CapabilitiesOut,
    summary="Decision classes, setup statuses, weights and documented methodology",
)
def capabilities():
    return schema.CapabilitiesOut(
        decisions=dict(DEFINITIONS),
        setup_statuses=dict(STATUS_MEANING),
        signal_weights=dict(SIGNAL_WEIGHTS),
        opportunity_weights=dict(OPPORTUNITY_WEIGHTS),
        fusion_methodology=METHODOLOGY,
        risk_reward_thresholds=dict(MIN_RISK_REWARD_BY_PREFERENCE),
        charge_rates=dict(DEFAULT_CHARGES),
        charges_note=CHARGES_NOTE,
        tools=[
            "fuse_signals", "classify_trade_setup", "evaluate_opportunity",
            "generate_trade_levels", "calculate_risk_reward", "generate_trade_scenarios",
            "challenge_trade_setup", "check_safety", "make_trade_decision",
            "generate_trade_plan", "compare_trade_candidates",
        ],
        not_implemented=[
            "Position sizing to a risk budget, portfolio risk and allocation (Phase 7)",
            "Live monitoring, alerts and trade management (Phase 8)",
            "Backtesting and strategy research (Phase 9)",
            "Trading journal and self-improvement (Phase 10)",
            "Broker integration and order execution - never, in any phase, without "
            "explicit authorisation",
        ],
    )


@router.get(
    "/signals/{symbol}", response_model=schema.FusionOut,
    summary="Fused signals, agreements, conflicts and vetoes",
)
def signals(
    symbol: str,
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        return convert.fusion(service.yahoo_symbol(symbol), service.fuse_signals(symbol, refresh=refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/setup/{symbol}", response_model=schema.SetupClassificationOut,
    summary="Named setups present, each with its lifecycle status",
)
def setup(
    symbol: str,
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        return convert.classification(service.classify_trade_setup(symbol, refresh=refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/opportunity/{symbol}", response_model=schema.OpportunityOut,
    summary="Opportunity evaluation with its score breakdown",
)
def opportunity(
    symbol: str,
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        return convert.opportunity(service.evaluate_opportunity(symbol, refresh=refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/levels/{symbol}", response_model=schema.TradeLevelsOut,
    summary="Conditional entry, stop and targets, or the reasons they were refused",
)
def levels(
    symbol: str,
    setup_key: Optional[str] = Query(None, description="Plan a specific setup instead of the primary one"),
    risk_preference: schema.RiskPreference = Query("moderate"),
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        plan = service.generate_trade_levels(
            symbol, setup_key=setup_key, refresh=refresh,
            preferences=UserPreferences(risk_preference=risk_preference),
        )
        return convert.levels(service.yahoo_symbol(symbol), plan)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.post(
    "/risk-reward", response_model=schema.RiskRewardOut,
    summary="Price a caller's own levels (deterministic, no fetching)",
)
def risk_reward(payload: schema.RiskRewardIn = Body(...)):
    # The pure function, not the service: this route needs no provider, no
    # network and no symbol, so constructing a service would only add failure
    # modes to a piece of arithmetic.
    result = calculate_risk_reward(
        payload.entry_low, payload.entry_high, payload.stop_loss,
        payload.target1, payload.target2,
        direction=payload.direction, risk_preference=payload.risk_preference,
    )
    out = convert.risk_reward(result)
    if out is None:  # pragma: no cover - calculate_risk_reward always returns
        raise HTTPException(status_code=500, detail="No risk/reward result was produced.")
    return out


@router.get(
    "/safety/{symbol}", response_model=schema.SafetyOut,
    summary="Data-quality and safety gate for this symbol",
)
def safety(
    symbol: str,
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        return convert.safety(service.yahoo_symbol(symbol), service.check_safety(symbol, refresh=refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/critic/{symbol}", response_model=schema.CriticOut,
    summary="Independent challenge to the proposed trade",
)
def critic(
    symbol: str,
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        return convert.critic(service.challenge_trade_setup(symbol, refresh=refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/decide/{symbol}", response_model=schema.DecisionOut,
    summary="Trade decision classification with its rules made explicit",
)
def decide(
    symbol: str,
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        return convert.decision(service.make_trade_decision(symbol, refresh=refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/scenarios/{symbol}", response_model=schema.BudgetOut,
    summary="Budget feasibility and profit/loss scenarios",
)
def scenarios(
    symbol: str,
    capital: Optional[float] = Query(None, gt=0, description="Available capital in rupees"),
    max_acceptable_loss: Optional[float] = Query(None, gt=0),
    refresh: bool = Query(False),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        result = service.generate_trade_scenarios(
            symbol, capital=capital, max_acceptable_loss=max_acceptable_loss, refresh=refresh
        )
        out = convert.budget(result)
        if out is None:  # pragma: no cover
            raise HTTPException(status_code=500, detail="No scenario was produced.")
        return out
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.post(
    "/plan/{symbol}", response_model=schema.TradePlanOut,
    summary="The full structured trade plan",
)
def plan(
    symbol: str,
    preferences: Optional[schema.PreferencesIn] = Body(None),
    refresh: bool = Query(False),
    use_ai: Optional[bool] = Query(
        None,
        description=(
            "Ask the configured model to narrate the measured figures. Off unless both this "
            "flag and AI_INTERPRETATION_ENABLED are set; the deterministic explanation is "
            "always produced either way."
        ),
    ),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        result = service.generate_trade_plan(
            symbol, preferences=_preferences(preferences), refresh=refresh, use_ai=use_ai
        )
        return convert.trade_plan(result)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.post(
    "/compare", response_model=schema.ComparisonOut,
    summary="Rank several candidates, or return no pick",
)
def compare(
    payload: schema.ComparisonIn = Body(...),
    service: DecisionService = Depends(get_decision_service),
):
    try:
        result = service.compare_trade_candidates(
            payload.symbols, preferences=_preferences(payload.preferences),
            refresh=payload.refresh,
        )
        return convert.comparison(result)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise
