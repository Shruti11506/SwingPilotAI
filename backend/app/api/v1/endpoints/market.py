"""Market Intelligence endpoints.

Every route returns provenance alongside the numbers: which source, when it was
fetched, which trading session it reflects, and what could not be retrieved.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.data.cache import market_cache
from app.schemas import market as schema
from app.services.market_service import MarketService

logger = get_logger(__name__)
router = APIRouter(prefix="/market", tags=["market"])


def get_market_service() -> MarketService:
    """FastAPI dependency.

    Tests override this with a fixture-backed service, so the whole pipeline is
    exercised without touching the network.
    """
    return MarketService()


def _handle(exc: Exception) -> None:
    """Map a failure to a truthful status code. Never returns placeholder data."""
    if isinstance(exc, RateLimited):
        raise HTTPException(
            status_code=429,
            detail=(
                "The market data provider is rate limiting us. Values are withheld "
                "rather than guessed. Try again in a few minutes."
            ),
        )
    if isinstance(exc, DataUnavailable):
        raise HTTPException(status_code=503, detail=f"Market data unavailable: {exc}")
    logger.exception("Unhandled market endpoint error")
    raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


@router.get(
    "/overview",
    response_model=schema.MarketOverview,
    summary="Full market intelligence snapshot",
)
def overview(
    breadth: bool = Query(
        True,
        description=(
            "Include breadth. Computing it downloads the whole universe, so it "
            "can be skipped for a faster response."
        ),
    ),
    service: MarketService = Depends(get_market_service),
) -> schema.MarketOverview:
    try:
        return service.build_overview(include_breadth=breadth)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _handle(exc)
        raise  # pragma: no cover - _handle always raises


@router.get(
    "/indices",
    response_model=List[schema.IndexSummary],
    summary="Index summaries only",
)
def indices(
    service: MarketService = Depends(get_market_service),
) -> List[schema.IndexSummary]:
    try:
        return service.build_overview(include_breadth=False).indices
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _handle(exc)
        raise  # pragma: no cover


@router.get("/regime", response_model=schema.RegimeInfo, summary="Market regime only")
def regime(service: MarketService = Depends(get_market_service)) -> schema.RegimeInfo:
    try:
        return service.build_overview().regime
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _handle(exc)
        raise  # pragma: no cover


@router.get("/briefing", response_model=schema.BriefingInfo, summary="Daily briefing")
def briefing(service: MarketService = Depends(get_market_service)) -> schema.BriefingInfo:
    try:
        return service.build_overview().briefing
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _handle(exc)
        raise  # pragma: no cover


@router.post("/cache/clear", summary="Drop cached market data")
def clear_cache() -> dict:
    before = market_cache.stats()
    market_cache.clear()
    return {"cleared": before, "now": market_cache.stats()}


@router.get("/sources", summary="What this phase uses for data, and its limits")
def sources() -> dict:
    from app.core.market_config import (
        BROAD_INDICES,
        DATA_SOURCE_NAME,
        DATA_SOURCE_NOTE,
        SECTORS,
        VIX_SYMBOL,
    )

    return {
        "provider": DATA_SOURCE_NAME,
        "note": DATA_SOURCE_NOTE,
        "requires_authentication": False,
        "cost": "free",
        "timeliness": "delayed / end-of-day for NSE indices",
        "symbols": {
            "indices": [
                {"key": i.key, "name": i.name, "symbol": i.symbol, "verification": i.status}
                for i in BROAD_INDICES
            ],
            "sectors": [
                {"key": s.key, "name": s.name, "symbol": s.symbol, "verification": s.status}
                for s in SECTORS
            ],
            "volatility": {"symbol": VIX_SYMBOL, "verification": "verified"},
        },
        "not_available_in_this_phase": [
            "Real-time or intraday quotes",
            "Official NSE advance/decline feed (breadth is computed from constituents)",
            "News, events and corporate actions",
            "Derivatives and option chain data",
        ],
    }
