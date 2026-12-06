"""Full technical analysis for one stock (sections 3, 4 and 15).

This is the single orchestrator the API and the future agent both call. It
assembles the engines in dependency order and attaches provenance to everything.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence

from app.analysis.indicators import (
    adx, atr, bollinger, ema, macd, pct_change, roc, rsi, sma,
)
from app.analysis.quality import DataQuality, clean_bars
from app.data.base import Bar, Series
from app.technical.momentum import MomentumResult, analyse_momentum
from app.technical.scoring import TechnicalScore, score_technicals
from app.technical.setups import AnalysisBundle, SetupScan, detect_setups
from app.technical.sr import LevelsResult, find_zones
from app.technical.structure import StructureResult, analyse_structure
from app.technical.trade_levels import TradeLevels, calculate_levels
from app.technical.trend import TrendResult, analyse_trend
from app.technical.volatility import VolatilityResult, analyse_stock_volatility
from app.technical.volume import VolumeResult, analyse_volume

RETURN_WINDOWS = {"1d": 1, "1w": 5, "1m": 21, "3m": 63}


@dataclass
class IndicatorSnapshot:
    sma20: Optional[float] = None
    sma50: Optional[float] = None
    sma200: Optional[float] = None
    ema20: Optional[float] = None
    ema50: Optional[float] = None
    ema200: Optional[float] = None
    rsi14: Optional[float] = None
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    atr14: Optional[float] = None
    atr_pct: Optional[float] = None
    roc10: Optional[float] = None
    bollinger_upper: Optional[float] = None
    bollinger_middle: Optional[float] = None
    bollinger_lower: Optional[float] = None
    bollinger_bandwidth_pct: Optional[float] = None
    adx14: Optional[float] = None
    plus_di: Optional[float] = None
    minus_di: Optional[float] = None
    unavailable: List[str] = field(default_factory=list)


@dataclass
class TechnicalReport:
    symbol: str
    name: str
    exchange: str = "NSE"
    timeframe: str = "daily"
    status: str = "ok"                  # ok | degraded | insufficient | failed
    price: Optional[float] = None
    previous_close: Optional[float] = None
    change: Optional[float] = None
    change_pct: Optional[float] = None
    returns: Dict[str, Optional[float]] = field(default_factory=dict)
    source: Optional[str] = None
    delayed: bool = True
    as_of: Optional[date] = None
    fetched_at: Optional[datetime] = None
    age_days: Optional[int] = None
    candles_analysed: int = 0
    data_quality: Optional[DataQuality] = None
    indicators: IndicatorSnapshot = field(default_factory=IndicatorSnapshot)
    trend: Optional[TrendResult] = None
    momentum: Optional[MomentumResult] = None
    volume: Optional[VolumeResult] = None
    structure: Optional[StructureResult] = None
    levels: Optional[LevelsResult] = None
    volatility: Optional[VolatilityResult] = None
    setups: Optional[SetupScan] = None
    trade_levels: Dict[str, TradeLevels] = field(default_factory=dict)
    score: Optional[TechnicalScore] = None
    relative_strength_1m: Optional[float] = None
    strengths: List[str] = field(default_factory=list)
    weaknesses: List[str] = field(default_factory=list)
    cannot_calculate: List[str] = field(default_factory=list)
    candles: List[Bar] = field(default_factory=list)


def _indicators(bars: Sequence[Bar]) -> IndicatorSnapshot:
    snapshot = IndicatorSnapshot()
    closes = [b.close for b in bars]

    for period in (20, 50, 200):
        setattr(snapshot, f"sma{period}", sma(closes, period))
        setattr(snapshot, f"ema{period}", ema(closes, period))
        if getattr(snapshot, f"ema{period}") is None:
            snapshot.unavailable.append(f"EMA/SMA {period}: fewer than {period} candles.")

    snapshot.rsi14 = rsi(closes, 14)
    if snapshot.rsi14 is None:
        snapshot.unavailable.append("RSI14: fewer than 15 candles.")

    values = macd(closes)
    if values:
        snapshot.macd_line = values["line"]
        snapshot.macd_signal = values["signal"]
        snapshot.macd_histogram = values["histogram"]
    else:
        snapshot.unavailable.append("MACD: fewer than 35 candles.")

    snapshot.atr14 = atr(bars, 14)
    if snapshot.atr14 is not None and bars[-1].close:
        snapshot.atr_pct = snapshot.atr14 / bars[-1].close * 100.0
    else:
        snapshot.unavailable.append("ATR14: fewer than 15 candles.")

    snapshot.roc10 = roc(closes, 10)

    band = bollinger(closes, 20)
    if band:
        snapshot.bollinger_upper = band["upper"]
        snapshot.bollinger_middle = band["middle"]
        snapshot.bollinger_lower = band["lower"]
        snapshot.bollinger_bandwidth_pct = band["bandwidth_pct"]
    else:
        snapshot.unavailable.append("Bollinger Bands: fewer than 20 candles.")

    values = adx(bars, 14)
    if values:
        snapshot.adx14 = values["adx"]
        snapshot.plus_di = values["plus_di"]
        snapshot.minus_di = values["minus_di"]
    else:
        snapshot.unavailable.append("ADX: fewer than 29 candles.")
    return snapshot


def build_report(
    series: Series,
    benchmark_returns: Optional[Dict[str, Optional[float]]] = None,
    timeframe: str = "daily",
    today: Optional[date] = None,
) -> TechnicalReport:
    report = TechnicalReport(symbol=series.symbol, name=series.name, timeframe=timeframe)
    report.source = series.source
    report.delayed = series.delayed
    report.fetched_at = series.fetched_at

    bars, quality = clean_bars(series.bars, today=today)
    report.data_quality = quality
    report.candles_analysed = quality.bars_out
    report.as_of = quality.last_day
    report.age_days = quality.age_days
    report.cannot_calculate.extend(quality.cannot_calculate)

    if not quality.usable:
        report.status = quality.status
        return report
    report.status = quality.status
    report.candles = list(bars)

    closes = [b.close for b in bars]
    report.price = round(bars[-1].close, 2)
    if len(bars) > 1:
        report.previous_close = round(bars[-2].close, 2)
        report.change = round(bars[-1].close - bars[-2].close, 2)
        change = pct_change(bars[-1].close, bars[-2].close)
        report.change_pct = round(change, 2) if change is not None else None

    for label, back in RETURN_WINDOWS.items():
        if len(closes) > back:
            value = pct_change(closes[-1], closes[-1 - back])
            report.returns[label] = round(value, 2) if value is not None else None
        else:
            report.returns[label] = None

    if benchmark_returns:
        own, bench = report.returns.get("1m"), benchmark_returns.get("1m")
        if own is not None and bench is not None:
            report.relative_strength_1m = round(own - bench, 2)
    else:
        report.cannot_calculate.append(
            "Relative strength: benchmark data was unavailable."
        )

    report.indicators = _indicators(bars)
    report.structure = analyse_structure(bars)
    report.trend = analyse_trend(bars, report.structure)
    report.momentum = analyse_momentum(bars, report.trend.classification)
    report.volume = analyse_volume(bars, recent_breakout=report.structure.recent_breakout)
    report.levels = find_zones(bars)
    report.volatility = analyse_stock_volatility(bars)

    bundle = AnalysisBundle(
        price=bars[-1].close,
        trend=report.trend,
        momentum=report.momentum,
        volume=report.volume,
        structure=report.structure,
        levels=report.levels,
        volatility=report.volatility,
        relative_strength_1m=report.relative_strength_1m,
        data_degraded=quality.status != "ok",
    )

    report.setups = detect_setups(bundle)
    for setup in report.setups.setups:
        report.trade_levels[setup.key] = calculate_levels(bundle, setup)

    quality_factor = 1.0
    if quality.status == "degraded":
        quality_factor = 0.9
    if report.candles_analysed < 200:
        quality_factor *= 0.85 + 0.15 * min(1.0, report.candles_analysed / 200)
    report.score = score_technicals(bundle, quality_factor)

    report.strengths = [*report.trend.evidence[:3], *report.momentum.evidence[:2],
                        *report.volume.evidence[:1]]
    report.weaknesses = [*report.trend.conflicts[:3], *report.momentum.conflicts[:2],
                         *report.volume.conflicts[:1]]
    for source in (report.structure, report.levels, report.volatility, report.momentum):
        report.cannot_calculate.extend(getattr(source, "unavailable", []))
    report.cannot_calculate.extend(report.indicators.unavailable)
    return report
