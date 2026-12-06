"""Market Intelligence orchestration.

Fetch once, analyse, assemble. The provider is injected so tests can run the
whole pipeline against deterministic fixtures with no network.
"""

from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Protocol, Sequence

from app.analysis.breadth import compute_breadth
from app.analysis.briefing import build_briefing
from app.analysis.levels import find_levels
from app.analysis.regime import classify_regime
from app.analysis.sectors import analyse_sectors
from app.analysis.trend import classify_trend, to_weekly
from app.analysis.volatility import analyse_volatility
from app.core.logging import get_logger
from app.core.market_config import (
    BENCHMARK_KEY,
    BROAD_INDICES,
    CACHE_TTL_HISTORY_SECONDS,
    DATA_SOURCE_NAME,
    DATA_SOURCE_NOTE,
    SECTORS,
    VIX_SYMBOL,
)
from app.data.base import DataUnavailable, ProviderStatus, Series
from app.data.cache import market_cache
from app.data.universe import Universe, fetch_universe
from app.data.yahoo import YahooProvider, market_date_note
from app.schemas import market as schema

logger = get_logger(__name__)

HISTORY_POINTS = 180
STALE_AFTER_DAYS = 5


class Provider(Protocol):
    def fetch_many(self, symbols: Sequence[str], names=None, period=None) -> tuple: ...


def _candles(series: Series, limit: int = HISTORY_POINTS) -> List[schema.CandlePoint]:
    bars = series.bars[-limit:]
    return [
        schema.CandlePoint(d=b.day, o=b.open, h=b.high, l=b.low, c=b.close, v=b.volume)
        for b in bars
    ]


def _trend_info(trend) -> schema.TrendInfo:
    return schema.TrendInfo(
        classification=trend.classification,
        label=trend.label,
        score=trend.score,
        structure=trend.structure,
        momentum_pct=trend.momentum_pct,
        emas=schema.EmaValues(**{k: v for k, v in trend.emas.items()}),
        evidence=trend.evidence,
        insufficient_data=trend.insufficient_data,
    )


class MarketService:
    def __init__(self, provider: Optional[Provider] = None, universe: Optional[Universe] = None):
        self.provider = provider or YahooProvider()
        self._universe = universe
        # Cache keys are scoped to the provider: two providers must never serve
        # each other's data, which previously let a failed fetch be backfilled
        # from a cache populated by a different source.
        self._provider_id = type(self.provider).__name__

    # -- universe ------------------------------------------------------------
    def universe(self) -> Universe:
        if self._universe is None:
            self._universe = market_cache.get_or_set(
                "universe", 24 * 3600, fetch_universe
            )
        return self._universe

    # -- the one call the page needs ----------------------------------------
    def build_overview(self, include_breadth: bool = True) -> schema.MarketOverview:
        index_symbols = [i.symbol for i in BROAD_INDICES]
        sector_symbols = [s.symbol for s in SECTORS]
        names = {i.symbol: i.name for i in BROAD_INDICES}
        names.update({s.symbol: s.name for s in SECTORS})
        names[VIX_SYMBOL] = "India VIX"

        wanted = sorted(set(index_symbols + sector_symbols + [VIX_SYMBOL]))
        series_map, status = self.provider.fetch_many(wanted, names=names, period="2y")

        benchmark_spec = next(i for i in BROAD_INDICES if i.key == BENCHMARK_KEY)
        benchmark = series_map.get(benchmark_spec.symbol)

        indices = self._index_summaries(series_map)
        sectors = analyse_sectors(series_map, SECTORS, benchmark)

        vix_series = series_map.get(VIX_SYMBOL)
        volatility = analyse_volatility(
            benchmark.bars if benchmark else [],
            vix_series.bars if vix_series else None,
        )

        levels = find_levels(benchmark.bars) if benchmark else None

        # A total provider failure must not be paired with cached breadth: that
        # would show a confident regime beside an "unavailable" data source.
        provider_down = status.succeeded == 0 and status.requested > 0
        breadth, universe = self._breadth(include_breadth, provider_down=provider_down)

        daily_trend = classify_trend(benchmark.bars) if benchmark else None
        weekly_trend = (
            classify_trend(to_weekly(benchmark.bars), momentum_lookback=4)
            if benchmark
            else None
        )

        regime = classify_regime(
            daily_trend_score=daily_trend.score if daily_trend else None,
            weekly_trend_score=weekly_trend.score if weekly_trend else None,
            breadth_score=breadth.score,
            sector_score=sectors.participation_score,
            volatility_percentile=volatility.percentile,
            volatility_label=volatility.label if volatility.classification != "unavailable" else None,
        )

        as_of = benchmark.as_of if benchmark else None
        briefing = build_briefing(
            regime=regime,
            index_summaries=[
                {
                    "name": i.name,
                    "last_close": i.last_close,
                    "change_pct": i.change_pct,
                    "trend_label": i.trend.label if i.trend else "unknown",
                }
                for i in indices
                if i.available and i.last_close is not None
            ],
            breadth=breadth,
            sectors=sectors,
            volatility=volatility,
            as_of=as_of.isoformat() if as_of else None,
        )

        return schema.MarketOverview(
            source=self._source_info(status, as_of),
            regime=self._regime_info(regime),
            indices=indices,
            breadth=self._breadth_info(breadth, universe),
            sectors=self._sectors_info(sectors),
            volatility=self._volatility_info(volatility),
            levels=self._levels_info(levels),
            briefing=schema.BriefingInfo(
                as_of=briefing.as_of,
                headline=briefing.headline,
                sections=[
                    schema.BriefingSectionInfo(title=s.title, lines=s.lines)
                    for s in briefing.sections
                ],
                disclaimer=briefing.disclaimer,
            ),
        )

    # -- pieces --------------------------------------------------------------
    def _index_summaries(self, series_map: Dict[str, Series]) -> List[schema.IndexSummary]:
        out: List[schema.IndexSummary] = []
        for spec in BROAD_INDICES:
            series = series_map.get(spec.symbol)
            if series is None or len(series.bars) < 2:
                out.append(
                    schema.IndexSummary(
                        key=spec.key,
                        name=spec.name,
                        symbol=spec.symbol,
                        available=False,
                        unavailable_reason=(
                            f"No data returned for {spec.symbol} "
                            f"(symbol status: {spec.status})."
                        ),
                    )
                )
                continue

            latest, previous = series.bars[-1], series.bars[-2]
            change = latest.close - previous.close
            trend = classify_trend(series.bars)
            weekly = to_weekly(series.bars)
            weekly_trend = classify_trend(weekly, momentum_lookback=4) if len(weekly) > 5 else None

            out.append(
                schema.IndexSummary(
                    key=spec.key,
                    name=spec.name,
                    symbol=spec.symbol,
                    last_close=round(latest.close, 2),
                    previous_close=round(previous.close, 2),
                    change=round(change, 2),
                    change_pct=round(change / previous.close * 100.0, 2) if previous.close else None,
                    day_high=round(latest.high, 2),
                    day_low=round(latest.low, 2),
                    as_of=latest.day,
                    trend=_trend_info(trend),
                    weekly_trend=_trend_info(weekly_trend) if weekly_trend else None,
                    history=_candles(series),
                    weekly_history=[
                        schema.CandlePoint(d=b.day, o=b.open, h=b.high, l=b.low, c=b.close, v=b.volume)
                        for b in weekly[-104:]
                    ],
                )
            )
        return out

    def _breadth(self, include: bool, provider_down: bool = False):
        from app.analysis.breadth import BreadthResult

        universe = self.universe()

        if not include:
            empty = BreadthResult(universe_size=universe.size)
            empty.unavailable.append("Breadth was not requested for this response.")
            return empty, universe

        if provider_down:
            blocked = BreadthResult(universe_size=universe.size)
            blocked.unavailable.append(
                "The data provider returned nothing for any index, so cached breadth "
                "is withheld rather than shown beside unavailable data."
            )
            return blocked, universe

        def _load():
            members, _status = self.provider.fetch_many(
                universe.yahoo_symbols, period="2y"
            )
            return (members, datetime.now(timezone.utc))

        try:
            members, computed_at = market_cache.get_or_set(
                f"breadth:{self._provider_id}:{universe.name}",
                CACHE_TTL_HISTORY_SECONDS,
                _load,
            )
        except DataUnavailable as exc:
            failed = BreadthResult(universe_size=universe.size)
            failed.unavailable.append(f"Constituent download failed: {exc}")
            return failed, universe

        result = compute_breadth(members, universe.size)
        age = (datetime.now(timezone.utc) - computed_at).total_seconds()
        if age > 60:
            result.evidence.append(
                f"Constituent data was fetched {int(age // 60)} minute(s) ago "
                f"(breadth is cached for up to {CACHE_TTL_HISTORY_SECONDS // 60} minutes)."
            )
        return result, universe

    # -- schema mapping ------------------------------------------------------
    def _source_info(self, status: ProviderStatus, as_of: Optional[date]) -> schema.SourceInfo:
        state: schema.DataState = "ok"
        if as_of is None:
            state = "unavailable"
        elif (datetime.now(timezone.utc).date() - as_of).days > STALE_AFTER_DAYS:
            state = "stale"
        return schema.SourceInfo(
            name=status.source or DATA_SOURCE_NAME,
            note=status.note or DATA_SOURCE_NOTE,
            delayed=True,
            fetched_at=status.fetched_at,
            as_of=as_of,
            as_of_note=market_date_note(as_of),
            state=state,
            coverage_pct=status.coverage_pct,
            failed_symbols=status.failed_symbols[:20],
        )

    def _regime_info(self, regime) -> schema.RegimeInfo:
        return schema.RegimeInfo(
            classification=regime.classification,
            label=regime.label,
            score=regime.score,
            confidence=regime.confidence,
            components=[
                schema.RegimeComponentInfo(
                    key=c.key, label=c.label, score=c.score,
                    weight=c.weight, detail=c.detail, available=c.available,
                )
                for c in regime.components
            ],
            posture=regime.posture,
            posture_label=regime.posture_label,
            posture_detail=regime.posture_detail,
            volatility_override=regime.volatility_override,
            evidence=regime.evidence,
            limitations=regime.limitations,
            weights=regime.weights,
        )

    def _breadth_info(self, breadth, universe: Universe) -> schema.BreadthInfo:
        return schema.BreadthInfo(
            advancing=breadth.advancing,
            declining=breadth.declining,
            unchanged=breadth.unchanged,
            advance_decline_ratio=breadth.advance_decline_ratio,
            pct_above_ema=breadth.pct_above_ema,
            new_52w_highs=breadth.new_52w_highs,
            new_52w_lows=breadth.new_52w_lows,
            participation=breadth.participation,
            participation_label=breadth.participation_label,
            score=breadth.score,
            universe_name=universe.name,
            universe_size=breadth.universe_size or universe.size,
            symbols_with_data=breadth.symbols_with_data,
            universe_is_fallback=universe.is_fallback,
            universe_as_of=universe.as_of,
            unavailable=breadth.unavailable,
            evidence=breadth.evidence,
        )

    def _sectors_info(self, analysis) -> schema.SectorsInfo:
        return schema.SectorsInfo(
            sectors=[
                schema.SectorInfo(
                    key=s.key, name=s.name, symbol=s.symbol, available=s.available,
                    unavailable_reason=s.unavailable_reason, returns=s.returns,
                    relative_strength=s.relative_strength, trend=s.trend,
                    trend_label=s.trend_label, momentum_pct=s.momentum_pct,
                    above_ema50=s.above_ema50, rank=s.rank, rotation=s.rotation,
                    score=s.score,
                    as_of=date.fromisoformat(s.as_of) if s.as_of else None,
                )
                for s in analysis.sectors
            ],
            leading=analysis.leading,
            improving=analysis.improving,
            weakening=analysis.weakening,
            lagging=analysis.lagging,
            benchmark_name=analysis.benchmark_name,
            participation_score=analysis.participation_score,
            evidence=analysis.evidence,
        )

    def _volatility_info(self, v) -> schema.VolatilityInfo:
        return schema.VolatilityInfo(
            classification=v.classification, label=v.label, atr_value=v.atr_value,
            atr_pct=v.atr_pct, historical_vol_pct=v.historical_vol_pct,
            percentile=v.percentile, daily_range_pct=v.daily_range_pct,
            gap_pct=v.gap_pct, vix=v.vix, vix_change_pct=v.vix_change_pct,
            implication=v.implication, evidence=v.evidence, unavailable=v.unavailable,
        )

    def _levels_info(self, levels) -> schema.LevelsInfo:
        if levels is None:
            return schema.LevelsInfo(
                unavailable=["Benchmark index data was unavailable."]
            )
        return schema.LevelsInfo(
            price=round(levels.price, 2) if levels.price else None,
            support=[
                schema.ZoneInfo(
                    lower=round(z.lower, 2), upper=round(z.upper, 2), mid=round(z.mid, 2),
                    touches=z.touches, kind=z.kind, distance_pct=z.distance_pct,
                )
                for z in levels.support
            ],
            resistance=[
                schema.ZoneInfo(
                    lower=round(z.lower, 2), upper=round(z.upper, 2), mid=round(z.mid, 2),
                    touches=z.touches, kind=z.kind, distance_pct=z.distance_pct,
                )
                for z in levels.resistance
            ],
            breakout_level=levels.breakout_level,
            breakdown_level=levels.breakdown_level,
            evidence=levels.evidence,
            unavailable=levels.unavailable,
        )
