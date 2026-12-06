"""Technical analysis service and the agent-callable tool surface (section 18).

Every function here is a real service function: structured arguments in,
structured dataclasses out, no UI dependency and no model in the path.
"""

from datetime import date
from typing import Dict, List, Optional, Sequence

from app.analysis.indicators import pct_change
from app.core.logging import get_logger
from app.core.market_config import BENCHMARK_KEY, BROAD_INDICES
from app.data.base import DataUnavailable, Series
from app.data.cache import market_cache
from app.data.yahoo import YahooProvider
from app.technical.compare import Comparison, compare_reports
from app.technical.report import RETURN_WINDOWS, TechnicalReport, build_report
from app.technical.structure import analyse_structure
from app.technical.trend import to_weekly_bars

logger = get_logger(__name__)

CACHE_TTL_SECONDS = 900
SUPPORTED_TIMEFRAMES = ("daily", "weekly")


class TechnicalService:
    def __init__(self, provider=None):
        self.provider = provider or YahooProvider()
        self._benchmark_spec = next(i for i in BROAD_INDICES if i.key == BENCHMARK_KEY)

    # -- data ---------------------------------------------------------------
    def _yahoo_symbol(self, symbol: str) -> str:
        symbol = symbol.strip().upper()
        if symbol.startswith("^") or "." in symbol:
            return symbol
        return f"{symbol}.NS"

    def _fetch(self, symbols: Sequence[str]) -> Dict[str, Series]:
        key = "tech:" + ",".join(sorted(symbols))

        def _load():
            series_map, _status = self.provider.fetch_many(list(symbols), period="2y")
            return series_map

        return market_cache.get_or_set(key, CACHE_TTL_SECONDS, _load)

    def _benchmark_returns(self, series: Optional[Series]) -> Optional[Dict[str, Optional[float]]]:
        if series is None or len(series.bars) < 2:
            return None
        closes = series.closes
        out: Dict[str, Optional[float]] = {}
        for label, back in RETURN_WINDOWS.items():
            if len(closes) > back:
                value = pct_change(closes[-1], closes[-1 - back])
                out[label] = round(value, 2) if value is not None else None
            else:
                out[label] = None
        return out

    # -- the main tool -------------------------------------------------------
    def analyze_stock(
        self, symbol: str, timeframe: str = "daily", today: Optional[date] = None
    ) -> TechnicalReport:
        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise ValueError(
                f"Unsupported timeframe '{timeframe}'. Supported: "
                f"{', '.join(SUPPORTED_TIMEFRAMES)}. Intraday is not offered because the "
                f"data provider does not serve reliable intraday history for NSE."
            )

        wanted = self._yahoo_symbol(symbol)
        series_map = self._fetch([wanted, self._benchmark_spec.symbol])
        series = series_map.get(wanted)
        if series is None:
            raise DataUnavailable(
                f"The data provider returned nothing for {wanted}. The symbol may not "
                f"exist on this provider, or the request was rate limited."
            )

        if timeframe == "weekly":
            series = Series(
                symbol=series.symbol, name=series.name, bars=to_weekly_bars(series.bars),
                source=series.source, fetched_at=series.fetched_at, interval="1wk",
                delayed=series.delayed,
            )

        benchmark = self._benchmark_returns(series_map.get(self._benchmark_spec.symbol))
        return build_report(series, benchmark, timeframe=timeframe, today=today)

    # -- focused tools, all reading the same report -------------------------
    def get_trend(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).trend

    def get_momentum(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).momentum

    def get_volume_analysis(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).volume

    def get_price_structure(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).structure

    def get_support_resistance(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).levels

    def get_volatility(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).volatility

    def detect_swing_setups(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).setups

    def evaluate_breakout(self, symbol: str, **kw):
        setups = self.analyze_stock(symbol, **kw).setups
        return next((s for s in setups.setups if s.key == "breakout"), None) if setups else None

    def evaluate_pullback(self, symbol: str, **kw):
        setups = self.analyze_stock(symbol, **kw).setups
        return next((s for s in setups.setups if s.key == "pullback"), None) if setups else None

    def calculate_technical_levels(self, symbol: str, setup_key: str = "breakout", **kw):
        return self.analyze_stock(symbol, **kw).trade_levels.get(setup_key)

    def get_technical_score(self, symbol: str, **kw):
        return self.analyze_stock(symbol, **kw).score

    def get_full_technical_report(self, symbol: str, **kw) -> TechnicalReport:
        return self.analyze_stock(symbol, **kw)

    # -- comparison ----------------------------------------------------------
    def compare_stocks(
        self, symbols: List[str], timeframe: str = "daily", today: Optional[date] = None
    ) -> Comparison:
        if not symbols:
            raise ValueError("Give at least one symbol to compare.")
        if len(symbols) > 10:
            raise ValueError("At most 10 symbols can be compared in one call.")

        wanted = [self._yahoo_symbol(s) for s in symbols]
        series_map = self._fetch([*wanted, self._benchmark_spec.symbol])
        benchmark = self._benchmark_returns(series_map.get(self._benchmark_spec.symbol))

        reports: List[TechnicalReport] = []
        for original, resolved in zip(symbols, wanted):
            series = series_map.get(resolved)
            if series is None:
                report = TechnicalReport(symbol=resolved, name=original, status="failed")
                report.cannot_calculate.append("The data provider returned nothing for this symbol.")
                reports.append(report)
                continue
            reports.append(build_report(series, benchmark, timeframe=timeframe, today=today))
        return compare_reports(reports)
