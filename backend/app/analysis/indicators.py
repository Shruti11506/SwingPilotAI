"""Indicator maths. Pure functions over plain lists - no pandas, no I/O.

Every function returns None rather than guessing when there is not enough data.
A short history must read as "unavailable", never as a number.
"""

from statistics import pstdev
from typing import List, Optional, Sequence

from app.data.base import Bar


def ema(values: Sequence[float], period: int) -> Optional[float]:
    """Exponential moving average of the final bar, or None if too short."""
    if period <= 0 or len(values) < period:
        return None
    k = 2.0 / (period + 1.0)
    # Seed with the SMA of the first `period` values, then walk forward.
    current = sum(values[:period]) / period
    for value in values[period:]:
        current = value * k + current * (1.0 - k)
    return current


def ema_series(values: Sequence[float], period: int) -> List[Optional[float]]:
    """EMA aligned to `values`; entries before the seed window are None."""
    out: List[Optional[float]] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return out
    k = 2.0 / (period + 1.0)
    current = sum(values[:period]) / period
    out[period - 1] = current
    for i in range(period, len(values)):
        current = values[i] * k + current * (1.0 - k)
        out[i] = current
    return out


def rsi(values: Sequence[float], period: int = 14) -> Optional[float]:
    """Wilder's RSI of the final bar, or None when history is too short.

    Returns 100.0 when there are no losses in the window - a real, if extreme,
    reading rather than a divide-by-zero guess.
    """
    if len(values) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(values)):
        delta = values[i] - values[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def true_range(current: Bar, previous: Optional[Bar]) -> float:
    if previous is None:
        return current.high - current.low
    return max(
        current.high - current.low,
        abs(current.high - previous.close),
        abs(current.low - previous.close),
    )


def atr(bars: Sequence[Bar], period: int = 14) -> Optional[float]:
    """Wilder's ATR of the final bar."""
    if len(bars) < period + 1:
        return None
    trs = [true_range(bars[i], bars[i - 1]) for i in range(1, len(bars))]
    current = sum(trs[:period]) / period
    for tr in trs[period:]:
        current = (current * (period - 1) + tr) / period
    return current


def pct_change(new: Optional[float], old: Optional[float]) -> Optional[float]:
    if new is None or old is None or old == 0:
        return None
    return (new - old) / old * 100.0


def returns(values: Sequence[float]) -> List[float]:
    """Simple period-over-period returns as fractions."""
    out: List[float] = []
    for i in range(1, len(values)):
        prev = values[i - 1]
        if prev == 0:
            continue
        out.append((values[i] - prev) / prev)
    return out


def historical_volatility(closes: Sequence[float], window: int = 20, annualise: bool = True) -> Optional[float]:
    """Standard deviation of daily returns, in percent."""
    if len(closes) < window + 1:
        return None
    rets = returns(closes[-(window + 1):])
    if len(rets) < 2:
        return None
    sd = pstdev(rets)
    if annualise:
        sd *= (252 ** 0.5)
    return sd * 100.0


def percentile_rank(value: Optional[float], population: Sequence[float]) -> Optional[float]:
    """Where `value` sits within `population`, 0-100."""
    if value is None or not population:
        return None
    below = sum(1 for p in population if p < value)
    equal = sum(1 for p in population if p == value)
    return round(100.0 * (below + 0.5 * equal) / len(population), 1)


def rolling_extremes(bars: Sequence[Bar], window: int) -> Optional[tuple]:
    """(highest high, lowest low) over the last `window` bars."""
    if not bars:
        return None
    sub = bars[-window:] if window < len(bars) else list(bars)
    return (max(b.high for b in sub), min(b.low for b in sub))


def gap_pct(current: Bar, previous: Optional[Bar]) -> Optional[float]:
    """Opening gap versus the previous close, in percent."""
    if previous is None or previous.close == 0:
        return None
    return (current.open - previous.close) / previous.close * 100.0


def daily_range_pct(bar: Bar) -> Optional[float]:
    if bar.close == 0:
        return None
    return (bar.high - bar.low) / bar.close * 100.0


def sma(values: Sequence[float], period: int) -> Optional[float]:
    """Simple moving average of the final bar, or None if too short."""
    if period <= 0 or len(values) < period:
        return None
    return sum(values[-period:]) / period


def sma_series(values: Sequence[float], period: int) -> List[Optional[float]]:
    """SMA aligned to `values`; entries before the first full window are None."""
    out: List[Optional[float]] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return out
    window = sum(values[:period])
    out[period - 1] = window / period
    for i in range(period, len(values)):
        window += values[i] - values[i - period]
        out[i] = window / period
    return out


def rsi_series(values: Sequence[float], period: int = 14) -> List[Optional[float]]:
    """Wilder's RSI aligned to `values`; None until the first full window."""
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < period + 1:
        return out

    gains, losses = [], []
    for i in range(1, len(values)):
        delta = values[i] - values[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    def _value(gain: float, loss: float) -> float:
        if loss == 0:
            return 100.0 if gain > 0 else 50.0
        rs = gain / loss
        return 100.0 - (100.0 / (1.0 + rs))

    out[period] = _value(avg_gain, avg_loss)
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        out[i + 1] = _value(avg_gain, avg_loss)
    return out


def slope_pct(series: Sequence[Optional[float]], lookback: int = 10) -> Optional[float]:
    """Percentage change of an indicator over `lookback` points.

    Used for moving-average slope: a rising average is a different thing from
    price merely sitting above a flat one.
    """
    usable = [v for v in series if v is not None]
    if len(usable) <= lookback:
        return None
    latest, earlier = usable[-1], usable[-1 - lookback]
    if earlier == 0:
        return None
    return (latest - earlier) / earlier * 100.0


def distance_pct(price: Optional[float], level: Optional[float]) -> Optional[float]:
    """How far price sits above (+) or below (-) a level, in percent."""
    if price is None or level is None or level == 0:
        return None
    return (price - level) / level * 100.0


# --- MACD -------------------------------------------------------------------
def macd(
    values: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9
) -> Optional[dict]:
    """MACD line, signal line and histogram, plus their recent series.

    Returns None when there is not enough history for the slow EMA plus the
    signal EMA, rather than emitting a crossover from a half-formed series.
    """
    if slow <= fast or len(values) < slow + signal:
        return None

    fast_series = ema_series(values, fast)
    slow_series = ema_series(values, slow)

    line: List[Optional[float]] = [
        (f - s) if (f is not None and s is not None) else None
        for f, s in zip(fast_series, slow_series)
    ]
    usable = [v for v in line if v is not None]
    if len(usable) < signal:
        return None

    signal_tail = ema_series(usable, signal)
    # Re-align the signal series with the original index space.
    signal_full: List[Optional[float]] = [None] * len(values)
    offset = len(values) - len(signal_tail)
    for i, v in enumerate(signal_tail):
        signal_full[offset + i] = v

    histogram: List[Optional[float]] = [
        (m - s) if (m is not None and s is not None) else None
        for m, s in zip(line, signal_full)
    ]

    return {
        "line": line[-1],
        "signal": signal_full[-1],
        "histogram": histogram[-1],
        "line_series": line,
        "signal_series": signal_full,
        "histogram_series": histogram,
    }


def crossover(series: Sequence[Optional[float]], other: Sequence[Optional[float]]) -> Optional[str]:
    """'bullish', 'bearish' or None, from the last two aligned points."""
    pairs = [
        (a, b) for a, b in zip(series, other) if a is not None and b is not None
    ]
    if len(pairs) < 2:
        return None
    (prev_a, prev_b), (now_a, now_b) = pairs[-2], pairs[-1]
    if prev_a <= prev_b and now_a > now_b:
        return "bullish"
    if prev_a >= prev_b and now_a < now_b:
        return "bearish"
    return None


# --- ATR series -------------------------------------------------------------
def atr_series(bars: Sequence[Bar], period: int = 14) -> List[Optional[float]]:
    """Wilder's ATR aligned to `bars`; None until the first full window."""
    out: List[Optional[float]] = [None] * len(bars)
    if len(bars) < period + 1:
        return out
    trs = [true_range(bars[i], bars[i - 1]) for i in range(1, len(bars))]
    current = sum(trs[:period]) / period
    out[period] = current
    for i in range(period, len(trs)):
        current = (current * (period - 1) + trs[i]) / period
        out[i + 1] = current
    return out


# --- Rate of change ---------------------------------------------------------
def roc(values: Sequence[float], period: int = 10) -> Optional[float]:
    """Percentage rate of change over `period` bars."""
    if len(values) <= period:
        return None
    past = values[-1 - period]
    if past == 0:
        return None
    return (values[-1] - past) / past * 100.0


# --- Bollinger Bands --------------------------------------------------------
def bollinger(
    values: Sequence[float], period: int = 20, deviations: float = 2.0
) -> Optional[dict]:
    """Middle (SMA), upper and lower bands, plus bandwidth and %B."""
    if len(values) < period:
        return None
    window = values[-period:]
    middle = sum(window) / period
    variance = sum((v - middle) ** 2 for v in window) / period
    sd = variance ** 0.5
    upper = middle + deviations * sd
    lower = middle - deviations * sd
    width = (upper - lower) / middle * 100.0 if middle else None
    price = values[-1]
    percent_b = ((price - lower) / (upper - lower)) if upper != lower else None
    return {
        "middle": middle,
        "upper": upper,
        "lower": lower,
        "bandwidth_pct": width,
        "percent_b": percent_b,
    }


def bandwidth_series(values: Sequence[float], period: int = 20, deviations: float = 2.0) -> List[Optional[float]]:
    """Bollinger bandwidth over time - the standard squeeze measure."""
    out: List[Optional[float]] = [None] * len(values)
    for i in range(period - 1, len(values)):
        band = bollinger(values[: i + 1], period, deviations)
        out[i] = band["bandwidth_pct"] if band else None
    return out


# --- ADX --------------------------------------------------------------------
def adx(bars: Sequence[Bar], period: int = 14) -> Optional[dict]:
    """Wilder's ADX with +DI and -DI. None when history is too short.

    ADX measures trend STRENGTH only; +DI versus -DI carries the direction.
    """
    if len(bars) < period * 2 + 1:
        return None

    plus_dm: List[float] = []
    minus_dm: List[float] = []
    trs: List[float] = []
    for i in range(1, len(bars)):
        up = bars[i].high - bars[i - 1].high
        down = bars[i - 1].low - bars[i].low
        plus_dm.append(up if (up > down and up > 0) else 0.0)
        minus_dm.append(down if (down > up and down > 0) else 0.0)
        trs.append(true_range(bars[i], bars[i - 1]))

    def _smooth(seq: Sequence[float]) -> List[float]:
        smoothed = [sum(seq[:period])]
        for value in seq[period:]:
            smoothed.append(smoothed[-1] - smoothed[-1] / period + value)
        return smoothed

    tr_s, plus_s, minus_s = _smooth(trs), _smooth(plus_dm), _smooth(minus_dm)

    dx: List[float] = []
    for tr_v, plus_v, minus_v in zip(tr_s, plus_s, minus_s):
        if tr_v == 0:
            continue
        plus_di = 100.0 * plus_v / tr_v
        minus_di = 100.0 * minus_v / tr_v
        total = plus_di + minus_di
        if total == 0:
            continue
        dx.append(100.0 * abs(plus_di - minus_di) / total)

    if len(dx) < period:
        return None

    adx_value = sum(dx[:period]) / period
    for value in dx[period:]:
        adx_value = (adx_value * (period - 1) + value) / period

    tr_last = tr_s[-1]
    return {
        "adx": adx_value,
        "plus_di": 100.0 * plus_s[-1] / tr_last if tr_last else None,
        "minus_di": 100.0 * minus_s[-1] / tr_last if tr_last else None,
    }


# --- Volume -----------------------------------------------------------------
def average_volume(bars: Sequence[Bar], period: int = 20) -> Optional[float]:
    volumes = [b.volume for b in bars[-period:] if b.volume is not None]
    if len(volumes) < max(2, period // 2):
        return None
    return sum(volumes) / len(volumes)


def relative_volume(bars: Sequence[Bar], period: int = 20) -> Optional[float]:
    average = average_volume(bars, period)
    latest = bars[-1].volume if bars else None
    if average is None or not average or latest is None:
        return None
    return latest / average
