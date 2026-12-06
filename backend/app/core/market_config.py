"""Market Intelligence configuration.

Every symbol, weight and threshold the engine uses lives here, so the analysis
can be tuned without touching analytical code.

Symbol verification (checked 2026-11-29 against Yahoo Finance):
  verified   - the quote page was confirmed to exist.
  unverified - follows Yahoo's documented NSE convention but was not confirmed
               individually. If it does not resolve at runtime the API reports
               that series as unavailable. It is never faked.
"""

from dataclasses import dataclass
from typing import Dict, List, Literal

SymbolStatus = Literal["verified", "unverified"]


@dataclass(frozen=True)
class IndexSpec:
    key: str
    name: str
    symbol: str
    status: SymbolStatus = "unverified"
    is_benchmark: bool = False


@dataclass(frozen=True)
class SectorSpec:
    key: str
    name: str
    symbol: str
    status: SymbolStatus = "unverified"


# --- Broad market indices ---------------------------------------------------
BROAD_INDICES: List[IndexSpec] = [
    IndexSpec("nifty50", "NIFTY 50", "^NSEI", "verified", is_benchmark=True),
    IndexSpec("banknifty", "NIFTY BANK", "^NSEBANK", "verified"),
    IndexSpec("nifty100", "NIFTY 100", "^CNX100", "verified"),
    IndexSpec("nifty500", "NIFTY 500", "^CRSLDX", "verified"),
    IndexSpec("niftynext50", "NIFTY NEXT 50", "^NSMIDCP", "unverified"),
    IndexSpec("midcap150", "NIFTY MIDCAP 150", "NIFTYMIDCAP150.NS", "verified"),
    IndexSpec("smallcap250", "NIFTY SMALLCAP 250", "NIFTYSMLCAP250.NS", "unverified"),
]

BENCHMARK_KEY = "nifty50"

# --- Sector indices ---------------------------------------------------------
SECTORS: List[SectorSpec] = [
    SectorSpec("bank", "Banking", "^NSEBANK", "verified"),
    SectorSpec("it", "IT", "^CNXIT", "verified"),
    SectorSpec("pharma", "Pharma", "^CNXPHARMA", "verified"),
    SectorSpec("auto", "Auto", "^CNXAUTO", "unverified"),
    SectorSpec("fmcg", "FMCG", "^CNXFMCG", "unverified"),
    SectorSpec("metal", "Metal", "^CNXMETAL", "unverified"),
    SectorSpec("realty", "Realty", "^CNXREALTY", "unverified"),
    SectorSpec("energy", "Energy", "^CNXENERGY", "unverified"),
    SectorSpec("infra", "Infrastructure", "^CNXINFRA", "unverified"),
    SectorSpec("media", "Media", "^CNXMEDIA", "unverified"),
    SectorSpec("psubank", "PSU Bank", "^CNXPSUBANK", "unverified"),
    SectorSpec("finserv", "Financial Services", "^CNXFIN", "unverified"),
]

# India VIX. Yahoo serves it as a delayed NSE quote.
VIX_SYMBOL = "^INDIAVIX"
VIX_STATUS: SymbolStatus = "verified"

# --- Regime scoring ---------------------------------------------------------
# Each component contributes a score in [-1, +1]; the weighted sum is mapped to
# a regime band. Weights must sum to 1.0 (asserted in tests).
REGIME_WEIGHTS: Dict[str, float] = {
    "daily_trend": 0.30,
    "weekly_trend": 0.25,
    "breadth": 0.25,
    "sector_participation": 0.20,
}

# Score thresholds, highest first. A score at or above the bound takes the band.
REGIME_BANDS: List[tuple] = [
    (0.60, "strong_bull", "Strong Bull Market"),
    (0.25, "bull", "Bullish Market"),
    (-0.25, "neutral", "Neutral / Sideways"),
    (-0.60, "bear", "Bearish Market"),
    (-1.01, "strong_bear", "Strong Bear Market"),
]

# Volatility above this percentile of its own 1-year range forces the
# "high volatility / uncertain" regime regardless of direction.
VOLATILITY_OVERRIDE_PERCENTILE = 85.0

# --- Trend engine -----------------------------------------------------------
EMA_PERIODS = (20, 50, 200)
TREND_STRUCTURE_LOOKBACK = 60      # bars used for higher-high / lower-low checks
TREND_SWING_WINDOW = 5             # bars either side that define a swing point

# --- Volatility -------------------------------------------------------------
ATR_PERIOD = 14
HISTORICAL_VOL_WINDOW = 20
VOLATILITY_BANDS = [
    (0.0, "low", "Low"),
    (25.0, "normal", "Normal"),
    (50.0, "elevated", "Elevated"),
    (75.0, "high", "High"),
    (90.0, "extreme", "Extreme"),
]

# --- Breadth ----------------------------------------------------------------
# Chosen with the user on 2026-11-29: NIFTY 100 balances a meaningful breadth
# read against Yahoo's rate limits.
BREADTH_UNIVERSE_KEY = "nifty100"
BREADTH_EMA_PERIODS = (20, 50, 200)
FIFTY_TWO_WEEK_BARS = 252

BREADTH_BANDS = [
    (70.0, "strong", "Strong"),
    (55.0, "healthy", "Healthy"),
    (40.0, "weak", "Weak"),
    (0.0, "deteriorating", "Deteriorating"),
]

# --- Support / resistance ---------------------------------------------------
LEVEL_SWING_WINDOW = 5
LEVEL_CLUSTER_PCT = 0.75   # levels within this % of each other form one zone
MAX_LEVELS_PER_SIDE = 4

# --- Caching ----------------------------------------------------------------
# Yahoo data for Indian indices is delayed, so sub-minute refreshes buy nothing
# and risk YFRateLimitError.
CACHE_TTL_QUOTE_SECONDS = 300
CACHE_TTL_HISTORY_SECONDS = 1800
CACHE_TTL_BREADTH_SECONDS = 3600

DATA_SOURCE_NAME = "Yahoo Finance"
DATA_SOURCE_NOTE = (
    "Unofficial, free endpoint. NSE index quotes are delayed, never real time, "
    "and carry no uptime guarantee."
)


def all_symbols() -> List[str]:
    """Every symbol the engine may request, for cache warming and diagnostics."""
    out = [i.symbol for i in BROAD_INDICES] + [s.symbol for s in SECTORS] + [VIX_SYMBOL]
    return sorted(set(out))
