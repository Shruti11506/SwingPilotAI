"""Stock universe and watchlist endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query

from app.schemas import scanner as schema
from app.services.universe_service import PersistenceUnavailable, UniverseService

router = APIRouter(prefix="/universe", tags=["universe"])


def get_universe_service() -> UniverseService:
    return UniverseService()


def _persistence_error(exc: PersistenceUnavailable):
    raise HTTPException(status_code=503, detail=str(exc))


@router.get("", response_model=schema.UniverseList, summary="Universes we can populate")
def list_universes(service: UniverseService = Depends(get_universe_service)):
    return service.list_universes()


@router.get("/search", response_model=List[schema.StockInfo], summary="Search by symbol or name")
def search(
    q: str = Query(..., min_length=1, description="Symbol or company name fragment"),
    limit: int = Query(25, ge=1, le=100),
    service: UniverseService = Depends(get_universe_service),
):
    return [
        schema.StockInfo(symbol=c.symbol, name=c.name, industry=c.industry, isin=c.isin)
        for c in service.search(q, limit)
    ]


@router.get("/{key}", response_model=schema.UniverseDetail, summary="Universe constituents")
def get_universe(key: str, service: UniverseService = Depends(get_universe_service)):
    try:
        universe = service.get_universe(key)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return schema.UniverseDetail(
        key=universe.key,
        name=universe.name,
        source=universe.source,
        as_of=universe.as_of,
        is_fallback=universe.is_fallback,
        size=universe.size,
        constituents=[
            schema.StockInfo(symbol=c.symbol, name=c.name, industry=c.industry, isin=c.isin)
            for c in universe.constituents
        ],
        note=(
            "NSE's list could not be fetched, so a checked-in snapshot is in use. "
            "Constituents may be out of date."
            if universe.is_fallback
            else None
        ),
    )


# --- watchlists -------------------------------------------------------------
@router.get("/watchlists/all", response_model=List[schema.WatchlistInfo], summary="List watchlists")
def list_watchlists(service: UniverseService = Depends(get_universe_service)):
    try:
        return service.list_watchlists()
    except PersistenceUnavailable as exc:
        _persistence_error(exc)


@router.post("/watchlists", response_model=schema.WatchlistInfo, status_code=201, summary="Create a watchlist")
def create_watchlist(
    payload: schema.CreateWatchlist, service: UniverseService = Depends(get_universe_service)
):
    try:
        return service.create_watchlist(payload.name, payload.description)
    except PersistenceUnavailable as exc:
        _persistence_error(exc)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.delete("/watchlists/{watchlist_id}", status_code=204, summary="Delete a watchlist")
def delete_watchlist(watchlist_id: int, service: UniverseService = Depends(get_universe_service)):
    try:
        service.delete_watchlist(watchlist_id)
    except PersistenceUnavailable as exc:
        _persistence_error(exc)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/watchlists/{watchlist_id}/symbols", summary="Add a symbol to a watchlist")
def add_symbol(
    watchlist_id: int,
    payload: schema.AddSymbol,
    service: UniverseService = Depends(get_universe_service),
):
    try:
        return service.add_symbol(watchlist_id, payload.symbol, payload.note)
    except PersistenceUnavailable as exc:
        _persistence_error(exc)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/watchlists/{watchlist_id}/symbols/{symbol}", status_code=204, summary="Remove a symbol")
def remove_symbol(
    watchlist_id: int, symbol: str, service: UniverseService = Depends(get_universe_service)
):
    try:
        service.remove_symbol(watchlist_id, symbol)
    except PersistenceUnavailable as exc:
        _persistence_error(exc)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# --- candidate marks ---------------------------------------------------------
@router.get("/marks/all", summary="User marks by symbol")
def list_marks(service: UniverseService = Depends(get_universe_service)):
    return service.list_marks()


@router.post("/marks", summary="Mark a candidate interested / watch / rejected")
def set_mark(payload: schema.SetMark, service: UniverseService = Depends(get_universe_service)):
    try:
        return service.set_mark(payload.symbol, payload.mark, payload.note)
    except PersistenceUnavailable as exc:
        _persistence_error(exc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
