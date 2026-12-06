"""Per-stock screening metrics.

Pure Python over Bar lists, reusing the Phase 2 indicator and trend engines.
Every field is Optional: a metric that cannot be calculated is None, never a
filled-in placeholder, and `missing` lists what could not be computed and why.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Sequence

from app.analysis.indicators import (
    atr,
    daily_range_pct,
    ema,
    historical_volatility,
    pct_change,
    rsi,
)
from app.analysis.levels import find_levels
from app.analysis.trend import classify_trend, describe_structure
from app.data.base import Bar, Series

RETURN_WINDOWS = {"1d": 1, "1w": 5, "1m": 21, "3m": 63}


@dataclass
class StockMetrics:
    symbol: str
    name: str

    # --- price -------------------------------------------------------------
    price: Optional[float] = None
    previous_close: Optional[float] = None
    change_pct: Optional[float] = None
    returns: Dict[str, Optional[float]] = field(default_factory=dict)

    # --- trend -------------------------------------------------------------
    ema20: Optional[float] = None
    ema50: Optional[float] = None
    ema200: Optional[float] = None
    trend: Optional[str] = None
    trend_label: Optional[str] = None
    trend_score: Optional[float] = None
    structure: Optional[str] = None
    ema_aligned: Optional[bool] = None
    above_ema20: Optional[bool] = None
    above_ema50: Optional[bool] = None
    above_ema200: Optional[bool] = None

    # --- momentum / oscillators -------------------------------------------
    rsi14: Optional[float] = None
    momentum_pct: Optional[float] = None

    # --- volatility --------------------------------------------------------
    atr14: Optional[float] = None
    atr_pct: Optional[float] = None
    hist_vol_pct: Optional[float] = None
    daily_range_pct: Optional[float] = None

    # --- volume / liquidity ------------------------------------------------
    volume: Optional[float] = None
    avg_volume20: Optional[float] = None
    relative_volume: Optional[float] = None
    avg_traded_value20: Optional[float] = None

    # --- relative strength --------------------------------------------------
    relative_strength: Dict[str, Optional[float]] = field(default_factory=dict)

    # --- structure / levels --------------------------------------------------
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    pct_from_52w_high: Optional[float] = None
    nearest_resistance: Optional[float] = None
    nearest_support: Optional[float] = None
    distance_to_resistance_pct: Optional[float] = None
    distance_to_support_pct: Optional[float] = None
    pullback_from_recent_high_pct: Optional[float] = None

    # --- provenance ----------------------------------------------------------
    as_of: Optional[date] = None
    bars_available: int = 0
    source: Optional[str] = None
    missing: List[str] = field(default_factory=list)

    @property
    def has_core_data(self) -> bool:
        return self.price is not None and self.bars_available >= 2


def _returns(closes: Sequence[float]) -> Dict[str, Optional[float]]:
    out: Dict[str, Optional[float]] = {}
    for label, back in RETURN_WINDOWS.items():
        if len(closes) > back:
            value = pct_change(closes[-1], closes[-1 - back])
            out[label] = round(value, 2) if value is not None else None
        else:
            out[label] = None
    return out


def compute_metrics(
    series: Series,
    benchmark_returns: Optional[Dict[str, Optional[float]]] = None,
) -> StockMetrics:
    bars: List[Bar] = list(series.bars)
    m = StockMetrics(symbol=series.symbol, name=series.name)
    m.bars_available = len(bars)
    m.source = series.source
    m.as_of = series.as_of

    if not bars:
        m.missing.append("No price bars were returned.")
        return m

    closes = [b.close for b in bars]
    latest = bars[-1]
    m.price = round(latest.close, 2)
    m.volume = latest.volume

    if len(bars) > 1:
        m.previous_close = round(bars[-2].close, 2)
        change = pct_change(latest.close, bars[-2].close)
        m.change_pct = round(change, 2) if change is not None else None
    else:
        m.missing.append("Only one bar: daily change unavailable.")

    m.returns = _returns(closes)

    # --- trend -------------------------------------------------------------
    m.ema20 = ema(closes, 20)
    m.ema50 = ema(closes, 50)
    m.ema200 = ema(closes, 200)
    for period, value in (("20", m.ema20), ("50", m.ema50), ("200", m.ema200)):
        if value is None:
            m.missing.append(f"EMA{period}: fewer than {period} bars of history.")

    m.above_ema20 = latest.close > m.ema20 if m.ema20 is not None else None
    m.above_ema50 = latest.close > m.ema50 if m.ema50 is not None else None
    m.above_ema200 = latest.close > m.ema200 if m.ema200 is not None else None
    if m.ema20 is not None and m.ema50 is not None:
        m.ema_aligned = m.ema20 > m.ema50 and (m.ema200 is None or m.ema50 > m.ema200)

    trend = classify_trend(bars)
    m.trend = trend.classification
    m.trend_label = trend.label
    m.trend_score = trend.score
    m.momentum_pct = trend.momentum_pct
    m.structure = describe_structure(bars)

    # --- momentum ----------------------------------------------------------
    m.rsi14 = rsi(closes, 14)
    if m.rsi14 is None:
        m.missing.append("RSI14: fewer than 15 bars of history.")
    else:
        m.rsi14 = round(m.rsi14, 2)

    # --- volatility --------------------------------------------------------
    m.atr14 = atr(bars, 14)
    if m.atr14 is None:
        m.missing.append("ATR14: fewer than 15 bars of history.")
    elif latest.close:
        m.atr_pct = round(m.atr14 / latest.close * 100.0, 3)
        m.atr14 = round(m.atr14, 3)
    m.hist_vol_pct = historical_volatility(closes, 20)
    if m.hist_vol_pct is not None:
        m.hist_vol_pct = round(m.hist_vol_pct, 2)
    m.daily_range_pct = daily_range_pct(latest)
    if m.daily_range_pct is not None:
        m.daily_range_pct = round(m.daily_range_pct, 2)

    # --- volume ------------------------------------------------------------
    volumes = [b.volume for b in bars[-20:] if b.volume is not None]
    if len(volumes) >= 10:
        m.avg_volume20 = round(sum(volumes) / len(volumes), 0)
        if m.avg_volume20 and latest.volume is not None:
            m.relative_volume = round(latest.volume / m.avg_volume20, 2)
        values = [
            b.close * b.volume for b in bars[-20:] if b.volume is not None
        ]
        if values:
            m.avg_traded_value20 = round(sum(values) / len(values), 0)
    else:
        m.missing.append("Volume averages: provider reported too few volume values.")

    # --- relative strength --------------------------------------------------
    if benchmark_returns:
        for label, own in m.returns.items():
            bench = benchmark_returns.get(label)
            m.relative_strength[label] = (
                round(own - bench, 2) if own is not None and bench is not None else None
            )
    else:
        m.missing.append("Relative strength: benchmark data unavailable.")

    # --- 52-week and levels --------------------------------------------------
    window = bars[-252:] if len(bars) >= 252 else bars
    if len(window) >= 60:
        m.high_52w = round(max(b.high for b in window), 2)
        m.low_52w = round(min(b.low for b in window), 2)
        if m.high_52w:
            m.pct_from_52w_high = round((latest.close - m.high_52w) / m.high_52w * 100.0, 2)
    else:
        m.missing.append("52-week range: fewer than 60 bars of history.")

    levels = find_levels(bars)
    if levels.resistance:
        zone = levels.resistance[0]
        m.nearest_resistance = round(zone.mid, 2)
        m.distance_to_resistance_pct = zone.distance_pct
    if levels.support:
        zone = levels.support[0]
        m.nearest_support = round(zone.mid, 2)
        m.distance_to_support_pct = zone.distance_pct

    recent = bars[-40:] if len(bars) >= 40 else bars
    recent_high = max(b.high for b in recent)
    if recent_high:
        m.pullback_from_recent_high_pct = round(
            (latest.close - recent_high) / recent_high * 100.0, 2
        )

    return m
