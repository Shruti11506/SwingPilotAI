"""Universe, stock and watchlist management.

The database is optional in this application, so every persistence call raises
PersistenceUnavailable when DATABASE_URL is unset; the API turns that into a
clear 503 rather than a stack trace or a silent empty list.
"""

from datetime import date
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.data.cache import market_cache
from app.data.universe import (
    NSE_INDEX_FILES,
    UNSUPPORTED_UNIVERSES,
    Constituent,
    Universe,
    available_universes,
    fetch_universe,
)
from app.db.session import get_session_factory
from app.models.scanner import CandidateMark, Stock, Watchlist, WatchlistItem

logger = get_logger(__name__)

UNIVERSE_CACHE_SECONDS = 24 * 3600
VALID_MARKS = ("interested", "watch", "rejected")


class PersistenceUnavailable(RuntimeError):
    """Raised when a feature needs the database and it is not configured."""


def _require_db() -> Session:
    if not settings.database_configured:
        raise PersistenceUnavailable(
            "This feature stores data, so it needs PostgreSQL. Set DATABASE_URL in "
            "backend/.env and run `alembic upgrade head`."
        )
    return get_session_factory()()


class UniverseService:
    # --- index universes ---------------------------------------------------
    def list_universes(self) -> Dict[str, List[dict]]:
        return {"available": available_universes(), "unsupported": UNSUPPORTED_UNIVERSES}

    def get_universe(self, key: str) -> Universe:
        if key not in NSE_INDEX_FILES:
            raise ValueError(
                f"Unsupported universe '{key}'. Supported: {', '.join(NSE_INDEX_FILES)}."
            )
        return market_cache.get_or_set(
            f"universe:{key}", UNIVERSE_CACHE_SECONDS, lambda: fetch_universe(key)
        )

    def search(self, query: str, limit: int = 25) -> List[Constituent]:
        """Search every cached index universe by symbol or company name."""
        needle = query.strip().lower()
        if not needle:
            return []
        seen: Dict[str, Constituent] = {}
        for key in NSE_INDEX_FILES:
            try:
                universe = self.get_universe(key)
            except Exception as exc:  # noqa: BLE001 - one bad list must not break search
                logger.debug("Universe %s unavailable for search: %s", key, exc)
                continue
            for c in universe.constituents:
                if c.symbol in seen:
                    continue
                if needle in c.symbol.lower() or (c.name and needle in c.name.lower()):
                    seen[c.symbol] = c
        return sorted(seen.values(), key=lambda c: c.symbol)[:limit]

    # --- stock repository --------------------------------------------------
    def upsert_stocks(self, constituents: List[Constituent]) -> int:
        session = _require_db()
        try:
            written = 0
            for c in constituents:
                existing = session.scalar(
                    select(Stock).where(Stock.symbol == c.symbol, Stock.exchange == "NSE")
                )
                if existing:
                    existing.name = c.name or existing.name
                    existing.industry = c.industry or existing.industry
                    existing.isin = c.isin or existing.isin
                else:
                    session.add(
                        Stock(symbol=c.symbol, exchange="NSE", name=c.name,
                              industry=c.industry, isin=c.isin)
                    )
                    written += 1
            session.commit()
            return written
        finally:
            session.close()

    def record_data_availability(
        self, symbol: str, available: bool, as_of: Optional[date]
    ) -> None:
        if not settings.database_configured:
            return
        session = get_session_factory()()
        try:
            stock = session.scalar(select(Stock).where(Stock.symbol == symbol))
            if stock:
                stock.data_available = available
                stock.last_data_at = as_of
                session.commit()
        finally:
            session.close()

    # --- watchlists --------------------------------------------------------
    def list_watchlists(self) -> List[dict]:
        session = _require_db()
        try:
            lists = session.scalars(select(Watchlist).order_by(Watchlist.name)).all()
            return [
                {
                    "id": w.id,
                    "name": w.name,
                    "description": w.description,
                    "created_at": w.created_at,
                    "symbols": [i.symbol for i in w.items],
                }
                for w in lists
            ]
        finally:
            session.close()

    def create_watchlist(self, name: str, description: Optional[str] = None) -> dict:
        session = _require_db()
        try:
            if session.scalar(select(Watchlist).where(Watchlist.name == name)):
                raise ValueError(f"A watchlist named '{name}' already exists.")
            watchlist = Watchlist(name=name, description=description)
            session.add(watchlist)
            session.commit()
            session.refresh(watchlist)
            return {"id": watchlist.id, "name": watchlist.name,
                    "description": watchlist.description, "symbols": []}
        finally:
            session.close()

    def delete_watchlist(self, watchlist_id: int) -> None:
        session = _require_db()
        try:
            watchlist = session.get(Watchlist, watchlist_id)
            if watchlist is None:
                raise ValueError(f"No watchlist with id {watchlist_id}.")
            session.delete(watchlist)
            session.commit()
        finally:
            session.close()

    def add_symbol(self, watchlist_id: int, symbol: str, note: Optional[str] = None) -> dict:
        session = _require_db()
        try:
            watchlist = session.get(Watchlist, watchlist_id)
            if watchlist is None:
                raise ValueError(f"No watchlist with id {watchlist_id}.")
            symbol = symbol.strip().upper()
            existing = session.scalar(
                select(WatchlistItem).where(
                    WatchlistItem.watchlist_id == watchlist_id,
                    WatchlistItem.symbol == symbol,
                )
            )
            if existing is None:
                session.add(WatchlistItem(watchlist_id=watchlist_id, symbol=symbol, note=note))
                session.commit()
            return {"watchlist_id": watchlist_id, "symbol": symbol,
                    "already_present": existing is not None}
        finally:
            session.close()

    def remove_symbol(self, watchlist_id: int, symbol: str) -> None:
        session = _require_db()
        try:
            item = session.scalar(
                select(WatchlistItem).where(
                    WatchlistItem.watchlist_id == watchlist_id,
                    WatchlistItem.symbol == symbol.strip().upper(),
                )
            )
            if item is None:
                raise ValueError(f"{symbol} is not on that watchlist.")
            session.delete(item)
            session.commit()
        finally:
            session.close()

    def watchlist_symbols(self, watchlist_id: int) -> List[str]:
        session = _require_db()
        try:
            watchlist = session.get(Watchlist, watchlist_id)
            if watchlist is None:
                raise ValueError(f"No watchlist with id {watchlist_id}.")
            return [item.symbol for item in watchlist.items]
        finally:
            session.close()

    # --- candidate marks ---------------------------------------------------
    def set_mark(self, symbol: str, mark: str, note: Optional[str] = None) -> dict:
        if mark not in VALID_MARKS:
            raise ValueError(f"Mark must be one of {', '.join(VALID_MARKS)}.")
        session = _require_db()
        try:
            symbol = symbol.strip().upper()
            existing = session.scalar(select(CandidateMark).where(CandidateMark.symbol == symbol))
            if existing:
                existing.mark = mark
                existing.note = note
            else:
                session.add(CandidateMark(symbol=symbol, mark=mark, note=note))
            session.commit()
            return {"symbol": symbol, "mark": mark, "note": note}
        finally:
            session.close()

    def list_marks(self) -> Dict[str, str]:
        if not settings.database_configured:
            return {}
        session = get_session_factory()()
        try:
            return {m.symbol: m.mark for m in session.scalars(select(CandidateMark)).all()}
        finally:
            session.close()
