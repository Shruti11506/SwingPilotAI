"""Fundamental analysis endpoints (Phase 5, step 9).

Each route is a thin wrapper over a service function, so the future
orchestrator can call either the HTTP route or the Python function and get the
same object - the Phase 4 contract, continued.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.data.fundamentals_base import UNSUPPORTED_EVENTS, UNSUPPORTED_METRICS
from app.data.providers import provider_registry
from app.fundamentals.trends import trend_summary
from app.research import ai, narrative
from app.schemas import research as schema
from app.services.fundamental_service import SUPPORTED_KINDS, FundamentalService
from . import _phase5 as convert

logger = get_logger(__name__)
router = APIRouter(prefix="/fundamentals", tags=["fundamentals"])


def get_fundamental_service() -> FundamentalService:
    return FundamentalService()


def fail(exc: Exception):
    """Shared failure mapping for every Phase 5 route."""
    if isinstance(exc, RateLimited):
        raise HTTPException(
            status_code=429,
            detail=(
                f"The data provider is rate limiting us ({exc}). No analysis is returned "
                f"rather than one built on partial data."
            ),
        )
    if isinstance(exc, DataUnavailable):
        raise HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc))
    logger.exception("Fundamental endpoint failed")
    raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


Kind = Query("annual", description=f"One of {', '.join(SUPPORTED_KINDS)}")


@router.get("/providers", response_model=schema.ProvidersOut, summary="Provider health and gaps")
def providers(service: FundamentalService = Depends(get_fundamental_service)):
    return schema.ProvidersOut(
        providers=[convert.provider_health(h) for h in provider_registry.all()],
        unsupported_metrics=dict(UNSUPPORTED_METRICS),
        unsupported_events=dict(UNSUPPORTED_EVENTS),
        ai=ai.ai_status(),
        note=(
            "Providers that cannot be used are listed with the reason rather than hidden. "
            "An empty panel in the UI should always be traceable to an entry here."
        ),
    )


@router.get("/profile/{symbol}", response_model=schema.CompanyProfileOut, summary="Company profile")
def company_profile(
    symbol: str,
    refresh: bool = Query(False),
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        return convert.profile(service.get_company_profile(symbol, refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/statements/{symbol}", response_model=schema.StatementSetOut, summary="Financial statements"
)
def statements(
    symbol: str,
    kind: schema.PeriodKind = Kind,
    refresh: bool = Query(False),
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        return convert.statement_set(service.get_financial_statements(symbol, kind, refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/metrics/{symbol}", response_model=schema.MetricsOut, summary="Fundamental metrics")
def fundamental_metrics(
    symbol: str,
    kind: schema.PeriodKind = Kind,
    refresh: bool = Query(False),
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        return convert.metrics_bundle(service.get_fundamental_metrics(symbol, kind, refresh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/trends/{symbol}", response_model=schema.TrendsOut, summary="Financial trend analysis")
def trends(
    symbol: str,
    kind: schema.PeriodKind = Kind,
    refresh: bool = Query(False),
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        findings = service.analyze_financial_trends(symbol, kind, refresh)
        statement_set = service._statements(symbol, kind)  # cached by the call above
        return convert.trends(
            symbol=service.yahoo_symbol(symbol), kind=kind, findings=findings,
            summary=trend_summary(findings),
            narrative_text=narrative.explain_trends(findings),
            coverage_note=statement_set.coverage_note if statement_set else None,
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/quality/{symbol}", response_model=schema.QualityOut, summary="Company quality score")
def quality(
    symbol: str,
    kind: schema.PeriodKind = Kind,
    refresh: bool = Query(False),
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        assessment = service.assess_company_quality(symbol, kind, refresh)
        return convert.quality(assessment, narrative.explain_quality(assessment))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/red-flags/{symbol}", response_model=schema.RedFlagsOut, summary="Financial red flags"
)
def red_flags(
    symbol: str,
    kind: schema.PeriodKind = Kind,
    refresh: bool = Query(False),
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        report = service.detect_financial_red_flags(symbol, kind, refresh)
        return convert.red_flags(report, narrative.explain_red_flags(report))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/valuation/{symbol}", response_model=schema.ValuationOut, summary="Valuation analysis"
)
def valuation(
    symbol: str,
    peers: Optional[str] = Query(
        None, description="Comma-separated peer symbols. Sector comparison is declined without at least three usable peers."
    ),
    refresh: bool = Query(False),
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        peer_list: List[str] = [p.strip() for p in (peers or "").split(",") if p.strip()]
        assessment = service.analyze_valuation(symbol, peers=peer_list or None, refresh=refresh)
        return convert.valuation(assessment, narrative.explain_valuation(assessment))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/compare", response_model=schema.ComparisonOut, summary="Compare fundamentals across stocks"
)
def compare(
    symbols: str = Query(..., description="Comma-separated, 2 to 8 symbols"),
    kind: schema.PeriodKind = Kind,
    service: FundamentalService = Depends(get_fundamental_service),
):
    try:
        wanted = [s.strip() for s in symbols.split(",") if s.strip()]
        return convert.comparison(service.compare_fundamentals(wanted, kind))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise
