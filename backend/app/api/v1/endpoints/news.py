"""Company news, news impact and corporate-event endpoints (Phase 5, step 9)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.logging import get_logger
from app.core.market_config import SECTORS
from app.data.base import DataUnavailable, RateLimited
from app.research import narrative
from app.schemas import research as schema
from app.services.fundamental_service import FundamentalService
from app.services.news_service import NewsService
from . import _phase5 as convert
from .fundamentals import fail

logger = get_logger(__name__)
router = APIRouter(prefix="/news", tags=["news"])


def get_news_service() -> NewsService:
    return NewsService()


def get_fundamental_service() -> FundamentalService:
    return FundamentalService()


@router.get("/sectors", summary="Sector keys available for sector news")
def sectors():
    return {
        "sectors": [{"key": s.key, "name": s.name, "symbol": s.symbol} for s in SECTORS],
        "note": (
            "There is no dedicated free sector-news source. Sector news is assembled from the "
            "sector index's own ticker feed and from any configured RSS feeds filtered on the "
            "sector name, and the response says which produced what."
        ),
    }


@router.get("/company/{symbol}", response_model=schema.NewsOut, summary="Company news with impact analysis")
def company_news(
    symbol: str,
    limit: Optional[int] = Query(None, ge=1, le=50),
    refresh: bool = Query(False),
    news: NewsService = Depends(get_news_service),
    fundamentals: FundamentalService = Depends(get_fundamental_service),
):
    """Analysis needs the company's own scale, so the profile is fetched first.

    If the profile is unavailable the news is still returned - with materiality
    reported as unmeasurable rather than computed against a guessed revenue.
    """
    try:
        company_name = None
        market_cap = None
        annual_revenue = None
        price_history = []
        try:
            profile = fundamentals.get_company_profile(symbol)
            company_name = profile.name
            market_cap = profile.market_cap
            bundle = fundamentals.bundle_for_research(symbol)
            if bundle.annual and bundle.annual.ok and bundle.annual.latest:
                annual_revenue = bundle.annual.latest.get("revenue")
        except (DataUnavailable, RateLimited) as exc:
            logger.info("News context unavailable for %s: %s", symbol, exc)

        grouped, fetched = news.analyze_news_impact(
            symbol=symbol, company_name=company_name, market_cap=market_cap,
            annual_revenue=annual_revenue, price_history=price_history,
            limit=limit, refresh=refresh,
        )
        return convert.news(
            symbol=news.yahoo_symbol(symbol), grouped=grouped, fetched=fetched,
            narrative_text=narrative.explain_news(grouped.groups),
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/sector/{sector_key}", response_model=schema.NewsOut, summary="Sector news")
def sector_news(
    sector_key: str,
    limit: Optional[int] = Query(None, ge=1, le=50),
    refresh: bool = Query(False),
    news: NewsService = Depends(get_news_service),
):
    try:
        grouped, fetched = news.get_sector_news(sector_key, limit=limit, refresh=refresh)
        return convert.news(
            symbol=fetched.symbol, grouped=grouped, fetched=fetched,
            narrative_text=narrative.explain_news(grouped.groups),
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise


@router.get("/events/{symbol}", response_model=schema.EventsOut, summary="Corporate events")
def corporate_events(
    symbol: str,
    refresh: bool = Query(False),
    include_news_derived: bool = Query(
        True, description="Also list event-shaped news items, labelled as news rather than filings"
    ),
    news: NewsService = Depends(get_news_service),
):
    try:
        intelligence = news.get_upcoming_events(symbol, refresh=refresh)
        derived = []
        if include_news_derived:
            try:
                grouped, _fetched = news.analyze_news_impact(symbol=symbol)
                derived = news.news_derived_events(grouped)
            except (DataUnavailable, RateLimited) as exc:
                logger.info("News-derived events unavailable for %s: %s", symbol, exc)
        return convert.events(intelligence, derived)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        fail(exc)
        raise
