"""Combined intelligence and the full stock research report (Phase 5, steps 6, 7, 9)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.logging import get_logger
from app.research import ai, narrative
from app.schemas import research as schema
from app.services.research_service import ResearchService
from . import _phase5 as convert
from .fundamentals import fail

logger = get_logger(__name__)
router = APIRouter(prefix="/research", tags=["research"])


def get_research_service() -> ResearchService:
    return ResearchService()


@router.get("/ai-status", summary="Whether AI interpretation is active, and what it costs")
def ai_status():
    return ai.ai_status()


@router.get(
    "/combined/{symbol}",
    response_model=schema.CombinedOut,
    summary="Combined technical + fundamental + news intelligence (no trade decision)",
)
def combined(
    symbol: str,
    kind: schema.PeriodKind = Query("annual"),
    refresh: bool = Query(False),
    service: ResearchService = Depends(get_research_service),
):
    try:
        intelligence = service.get_combined_intelligence(symbol, kind, refresh)
        return convert.combined(intelligence, narrative.explain_combined(intelligence))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get(
    "/report/{symbol}",
    response_model=schema.ResearchReportOut,
    summary="Full stock research report (research, not a recommendation)",
)
def report(
    symbol: str,
    kind: schema.PeriodKind = Query("annual"),
    peers: Optional[str] = Query(None, description="Comma-separated peer symbols for valuation comparison"),
    refresh: bool = Query(False),
    use_ai: Optional[bool] = Query(
        None,
        description=(
            "Leave unset to follow the server configuration. AI interpretation is off unless "
            "a provider, model and key are configured; it is never called otherwise."
        ),
    ),
    service: ResearchService = Depends(get_research_service),
):
    try:
        peer_list: List[str] = [p.strip() for p in (peers or "").split(",") if p.strip()]
        built = service.get_stock_research_report(
            symbol=symbol, kind=kind, refresh=refresh, peers=peer_list or None, use_ai=use_ai
        )
        narratives = {
            "quality": narrative.explain_quality(built.quality),
            "red_flags": narrative.explain_red_flags(built.red_flags),
            "valuation": narrative.explain_valuation(built.valuation),
            "combined": narrative.explain_combined(built.combined) if built.combined else "",
        }
        return convert.research_report(built, narratives)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise
