"""Yahoo Finance provider.

The only module in the application that touches yfinance or pandas. It converts
DataFrames into the plain Bar objects in app.data.base and nothing else.

Known characteristics of this source, surfaced rather than hidden:
  * NSE index quotes are DELAYED, never real time.
  * It is an unofficial endpoint with no uptime guarantee.
  * Heavy request volume raises YFRateLimitError, so symbols are batched into
    one call and results are cached.
"""

from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence

from app.core.logging import get_logger
from app.core.market_config import DATA_SOURCE_NAME, DATA_SOURCE_NOTE
from app.data.base import Bar, DataUnavailable, ProviderStatus, RateLimited, Series

logger = get_logger(__name__)

SOURCE = DATA_SOURCE_NAME


def _require_yfinance():
    try:
        import yfinance as yf  # noqa: PLC0415 - imported lazily so the API boots without it
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise DataUnavailable(
            "The 'yfinance' package is not installed. Run: pip install -r requirements.txt"
        ) from exc
    if hasattr(yf, "set_tz_cache_location"):
        try:
            import tempfile
            from pathlib import Path

            cache_dir = Path(tempfile.gettempdir()) / "yfinance"
            cache_dir.mkdir(parents=True, exist_ok=True)
            yf.set_tz_cache_location(str(cache_dir))
        except Exception:  # noqa: BLE001
            pass
    return yf


def _is_rate_limit(exc: Exception) -> bool:
    return "ratelimit" in type(exc).__name__.lower() or "too many requests" in str(exc).lower()


def _frame_to_bars(frame) -> List[Bar]:
    """Convert a yfinance DataFrame into Bars, skipping rows with no close."""
    bars: List[Bar] = []
    for index, row in frame.iterrows():
        close = row.get("Close")
        if close is None or close != close:  # NaN check without importing numpy
            continue
        day = index.date() if hasattr(index, "date") else index

        def _num(field: str) -> Optional[float]:
            value = row.get(field)
            if value is None or value != value:
                return None
            return float(value)

        open_ = _num("Open")
        high = _num("High")
        low = _num("Low")
        bars.append(
            Bar(
                day=day,
                open=open_ if open_ is not None else float(close),
                high=high if high is not None else float(close),
                low=low if low is not None else float(close),
                close=float(close),
                volume=_num("Volume"),
            )
        )
    bars.sort(key=lambda b: b.day)
    return bars


class YahooProvider:
    """Fetches daily bars. One network call per batch, never per symbol in a loop."""

    def __init__(self, period: str = "2y") -> None:
        self.period = period

    # -- single symbol -------------------------------------------------------
    def fetch_series(self, symbol: str, name: str, period: Optional[str] = None) -> Series:
        yf = _require_yfinance()
        try:
            frame = yf.Ticker(symbol).history(
                period=period or self.period,
                interval="1d",
                auto_adjust=True,
            )
        except Exception as exc:  # noqa: BLE001
            if _is_rate_limit(exc):
                raise RateLimited(f"Yahoo Finance rate limit hit for {symbol}") from exc
            raise DataUnavailable(f"{type(exc).__name__}: {exc}") from exc

        if frame is None or frame.empty:
            raise DataUnavailable(
                f"Yahoo Finance returned no rows for {symbol}. The symbol may be wrong "
                f"or temporarily unavailable."
            )

        bars = _frame_to_bars(frame)
        if not bars:
            raise DataUnavailable(f"No usable bars for {symbol}.")

        return Series(
            symbol=symbol,
            name=name,
            bars=bars,
            source=SOURCE,
            fetched_at=datetime.now(timezone.utc),
            delayed=True,
        )

    # -- many symbols in one request ----------------------------------------
    def fetch_many(
        self,
        symbols: Sequence[str],
        names: Optional[Dict[str, str]] = None,
        period: Optional[str] = None,
    ) -> tuple:
        """Return ({symbol: Series}, ProviderStatus). Missing symbols are reported."""
        names = names or {}
        status = ProviderStatus(
            source=SOURCE,
            note=DATA_SOURCE_NOTE,
            requested=len(symbols),
            fetched_at=datetime.now(timezone.utc),
        )
        if not symbols:
            return {}, status

        yf = _require_yfinance()
        try:
            frame = yf.download(
                list(symbols),
                period=period or self.period,
                interval="1d",
                auto_adjust=True,
                progress=False,
                group_by="ticker",
                threads=True,
            )
        except Exception as exc:  # noqa: BLE001
            if _is_rate_limit(exc):
                status.rate_limited = True
                raise RateLimited("Yahoo Finance rate limit hit on a batch download") from exc
            raise DataUnavailable(f"{type(exc).__name__}: {exc}") from exc

        out: Dict[str, Series] = {}
        if frame is None or frame.empty:
            status.failed_symbols = list(symbols)
            return out, status

        # With group_by="ticker" yfinance returns MultiIndex columns for several
        # symbols and flat columns for one. Handle both explicitly.
        multi = getattr(frame.columns, "nlevels", 1) > 1
        level0 = set(frame.columns.get_level_values(0)) if multi else set()

        for symbol in symbols:
            try:
                if multi:
                    sub = frame[symbol] if symbol in level0 else None
                else:
                    sub = frame
                if sub is None or sub.empty:
                    status.failed_symbols.append(symbol)
                    continue
                bars = _frame_to_bars(sub)
                if not bars:
                    status.failed_symbols.append(symbol)
                    continue
                out[symbol] = Series(
                    symbol=symbol,
                    name=names.get(symbol, symbol),
                    bars=bars,
                    source=SOURCE,
                    fetched_at=status.fetched_at or datetime.now(timezone.utc),
                    delayed=True,
                )
            except Exception as exc:  # noqa: BLE001 - one bad symbol must not sink the batch
                logger.debug("Symbol %s failed inside batch: %s", symbol, exc)
                status.failed_symbols.append(symbol)

        status.succeeded = len(out)
        if status.failed_symbols:
            logger.warning(
                "Batch download: %d/%d symbols returned data; missing: %s",
                status.succeeded,
                status.requested,
                ", ".join(status.failed_symbols[:10]),
            )
        return out, status


def market_date_note(as_of: Optional[date]) -> str:
    """Human wording for how old the newest bar is. Never says 'live'."""
    if as_of is None:
        return "No data available."
    delta = (datetime.now(timezone.utc).date() - as_of).days
    if delta <= 0:
        return f"Latest session: {as_of.isoformat()} (delayed quote)."
    if delta == 1:
        return f"Latest session: {as_of.isoformat()} (previous trading day)."
    return f"Latest session: {as_of.isoformat()} ({delta} days ago — market closed or data stale)."
