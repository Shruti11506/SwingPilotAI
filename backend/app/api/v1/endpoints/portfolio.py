"""Phase 8 portfolio & trade management API.

Reads degrade gracefully; mutations are append-only and idempotent. Domain-rule
violations (oversell, duplicate, bad state, insufficient cash) return 400 with
the reason the engine gave. The service is independent of the frontend so the
future Orchestrator can call these as tools.
"""

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.api.v1.endpoints import _portfolio_convert as convert
from app.core.logging import get_logger
from app.portfolio.errors import PortfolioError
from app.portfolio.ledger import KINDS
from app.portfolio.lifecycle import STATES
from app.schemas import portfolio as schema
from app.services.portfolio_service import PortfolioService

logger = get_logger(__name__)
router = APIRouter(prefix="/portfolio", tags=["portfolio"])

EXIT_REASONS = ("manual", "target1", "target2", "stop", "trail", "time", "invalidated")


def get_portfolio_service() -> PortfolioService:
    return PortfolioService()


def _fail(exc: Exception):
    if isinstance(exc, PortfolioError):
        raise HTTPException(status_code=400, detail=str(exc))
    logger.exception("portfolio operation failed")
    raise HTTPException(status_code=500, detail="portfolio operation failed")


@router.get("/capabilities", response_model=schema.CapabilitiesOut, summary="Lifecycle, kinds, scope")
def capabilities(service: PortfolioService = Depends(get_portfolio_service)):
    return schema.CapabilitiesOut(
        lifecycle_states=list(STATES), ledger_kinds=list(KINDS),
        exit_reasons=list(EXIT_REASONS),
        persistence_available=service.persistence_available,
        not_implemented=[
            "Strategy Lab and backtesting (Phase 9)",
            "AI trading journal and self-improvement (Phase 10)",
            "Full AI Orchestrator and conversational agent",
            "Monitoring scheduler, notifications and alerts",
            "Broker integration and real-money order execution - never without explicit authorisation",
        ],
        note=(
            "Records actual or manually-entered trades. The app never places a broker "
            "order. Figures are deterministic accounting, not predictions or advice."
        ),
    )


@router.get("/overview", response_model=schema.OverviewOut, summary="Portfolio overview")
def overview(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.overview(service.overview())
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/capital", response_model=schema.CapitalSummaryOut, summary="Capital & cash summary")
def capital(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.capital(service.capital_summary())
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/ledger", response_model=schema.LedgerPageOut, summary="Transaction ledger")
def ledger(limit: int = Query(100, gt=0, le=500), offset: int = Query(0, ge=0),
           service: PortfolioService = Depends(get_portfolio_service)):
    try:
        entries, total = service.ledger(limit=limit, offset=offset)
        return schema.LedgerPageOut(entries=[convert.ledger_entry(e) for e in entries],
                                    total=total, limit=limit, offset=offset)
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/deposit", response_model=schema.CapitalSummaryOut, summary="Record a deposit")
def deposit(payload: schema.DepositIn = Body(...),
            service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.capital(service.deposit(payload.amount, note=payload.note,
                                               key=payload.idempotency_key))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/withdraw", response_model=schema.CapitalSummaryOut, summary="Record a withdrawal")
def withdraw(payload: schema.WithdrawIn = Body(...),
             service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.capital(service.withdraw(payload.amount, note=payload.note,
                                                key=payload.idempotency_key))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/positions/open", response_model=schema.OpenResultOut, summary="Open a manual trade")
def open_manual(payload: schema.OpenManualIn = Body(...),
                service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.open_result(service.open_manual(
            symbol=payload.symbol, quantity=payload.quantity, entry_price=payload.entry_price,
            stop_loss=payload.stop_loss, target1=payload.target1, target2=payload.target2,
            sector=payload.sector, name=payload.name, exchange=payload.exchange,
            direction=payload.direction, thesis=payload.thesis,
            entry_rationale=payload.entry_rationale, setup_type=payload.setup_type,
            notes=payload.notes, key=payload.idempotency_key))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/positions/open-from-plan", response_model=schema.OpenResultOut,
             summary="Open a trade from a Phase 6 AI plan (requires confirmation)")
def open_from_plan(payload: schema.OpenFromPlanIn = Body(...),
                   service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.open_result(service.open_from_plan(
            symbol=payload.symbol, actual_entry_price=payload.actual_entry_price,
            quantity=payload.quantity, confirm=payload.confirm, actual_stop=payload.actual_stop,
            notes=payload.notes, refresh=payload.refresh, key=payload.idempotency_key))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/positions/{position_id}/add", response_model=schema.OpenResultOut,
             summary="Add to a position (must pass the risk engine)")
def add_to_position(position_id: int, payload: schema.AddIn = Body(...),
                    service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.open_result(service.add_to_position(
            position_id, quantity=payload.quantity, entry_price=payload.entry_price,
            override_risk=payload.override_risk, key=payload.idempotency_key))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/positions/{position_id}/exit", response_model=schema.ExitResultOut,
             summary="Record a partial or full exit")
def exit_position(position_id: int, payload: schema.ExitIn = Body(...),
                  service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.exit_result(service.exit_position(
            position_id, quantity=payload.quantity, exit_price=payload.exit_price,
            reason=payload.reason, note=payload.note, key=payload.idempotency_key))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.put("/positions/{position_id}/stop", response_model=schema.PositionDetailOut,
            summary="Update the stop-loss")
def update_stop(position_id: int, payload: schema.StopUpdateIn = Body(...),
                service: PortfolioService = Depends(get_portfolio_service)):
    try:
        service.update_stop(position_id, new_stop=payload.new_stop, reason=payload.reason)
        return convert.detail(service.position_detail(position_id))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/positions/{position_id}/stop/breakeven", response_model=schema.PositionDetailOut,
             summary="Move the stop to breakeven")
def stop_breakeven(position_id: int, service: PortfolioService = Depends(get_portfolio_service)):
    try:
        service.move_stop_to_breakeven(position_id)
        return convert.detail(service.position_detail(position_id))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.put("/positions/{position_id}/targets", response_model=schema.PositionDetailOut,
            summary="Update targets")
def update_targets(position_id: int, payload: schema.TargetUpdateIn = Body(...),
                   service: PortfolioService = Depends(get_portfolio_service)):
    try:
        service.update_targets(position_id, target1=payload.target1, target2=payload.target2,
                               reason=payload.reason)
        return convert.detail(service.position_detail(position_id))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/positions", response_model=list[schema.PositionOut], summary="Open positions")
def open_positions(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return [convert.position(p) for p in service.open_positions()]
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/positions/{position_id}", response_model=schema.PositionDetailOut,
            summary="Position detail")
def position_detail(position_id: int, service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.detail(service.position_detail(position_id))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/closed", response_model=dict, summary="Closed trades (paged)")
def closed_trades(limit: int = Query(50, gt=0, le=200), offset: int = Query(0, ge=0),
                  service: PortfolioService = Depends(get_portfolio_service)):
    try:
        rows, total = service.closed_trades(limit=limit, offset=offset)
        return {"trades": [convert.position(p).model_dump() for p in rows],
                "total": total, "limit": limit, "offset": offset}
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/positions/{position_id}/journal", response_model=schema.JournalOut, summary="Read journal")
def get_journal(position_id: int, service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert._journal(service.get_journal(position_id))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.put("/positions/{position_id}/journal", response_model=schema.JournalOut, summary="Update journal")
def update_journal(position_id: int, payload: schema.JournalIn = Body(...),
                   service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert._journal(service.update_journal(position_id, payload.model_dump()))
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/analytics", response_model=schema.PerformanceOut, summary="Performance analytics")
def analytics(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.performance(service.analytics())
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/equity-history", response_model=list[schema.EquityPointOut], summary="Equity history")
def equity_history(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return [schema.EquityPointOut(**pt) for pt in service.equity_history()]
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.post("/snapshot", response_model=dict, summary="Record an equity snapshot now")
def snapshot(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return service.snapshot_now()
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/reconcile", response_model=schema.ReconciliationOut, summary="Reconcile the account")
def reconcile(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        return convert.reconciliation(service.reconcile())
    except Exception as exc:  # noqa: BLE001
        _fail(exc)


@router.get("/context", response_model=dict, summary="Portfolio context for the future AI agent")
def context(service: PortfolioService = Depends(get_portfolio_service)):
    try:
        ctx = service.ai_context()
        return {
            "as_of": ctx.as_of, "capital": ctx.capital, "open_positions": ctx.open_positions,
            "sector_exposure": ctx.sector_exposure, "positions_near_stop": ctx.positions_near_stop,
            "active_stops": ctx.active_stops, "recent_trades": ctx.recent_trades,
            "performance": ctx.performance, "restrictions": ctx.restrictions, "note": ctx.note,
        }
    except Exception as exc:  # noqa: BLE001
        _fail(exc)
