"""The stock universe used for breadth.

Breadth has no free feed, so it is computed from the constituents of NIFTY 100.
The list is fetched from NSE's public index CSV when reachable and falls back to
a checked-in snapshot otherwise.

The snapshot is a *reference list*, not market data: it decides which symbols to
download, and every figure derived from it is computed from live bars. It can
still go stale (listings change), so its as-of date travels with the response and
the API reports how many symbols actually returned data.
"""

import csv
import io
from dataclasses import dataclass
from datetime import date
from typing import List, Optional

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)

NSE_CSV_BASE = "https://nsearchives.nseindia.com/content/indices"

#: Index CSVs NSE publishes publicly. Each is {key: (file, display name)}.
NSE_INDEX_FILES = {
    "nifty50": ("ind_nifty50list.csv", "NIFTY 50"),
    "nifty100": ("ind_nifty100list.csv", "NIFTY 100"),
    "nifty200": ("ind_nifty200list.csv", "NIFTY 200"),
    "nifty500": ("ind_nifty500list.csv", "NIFTY 500"),
}

NSE_NIFTY100_CSV = f"{NSE_CSV_BASE}/ind_nifty100list.csv"

# NSE rejects requests without browser-like headers.
_NSE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept": "text/csv,*/*",
    "Accept-Language": "en-US,en;q=0.9",
}

FALLBACK_AS_OF = date(2026, 5, 31)

#: Checked-in fallback. NSE symbols, without the Yahoo ".NS" suffix.
FALLBACK_SYMBOLS: List[str] = [
    "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
    "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BEL", "BHARTIARTL",
    "BPCL", "BRITANNIA", "CIPLA", "COALINDIA", "DRREDDY",
    "EICHERMOT", "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE",
    "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK", "INDUSINDBK",
    "INFY", "ITC", "JSWSTEEL", "KOTAKBANK", "LT",
    "LTIM", "M&M", "MARUTI", "NESTLEIND", "NTPC",
    "ONGC", "POWERGRID", "RELIANCE", "SBILIFE", "SBIN",
    "SHRIRAMFIN", "SUNPHARMA", "TATACONSUM", "TATASTEEL", "TCS",
    "TECHM", "TITAN", "TRENT", "ULTRACEMCO", "WIPRO",
]


@dataclass
class Constituent:
    symbol: str
    name: Optional[str] = None
    industry: Optional[str] = None
    isin: Optional[str] = None


@dataclass
class Universe:
    symbols: List[str]
    name: str
    source: str
    as_of: Optional[date]
    is_fallback: bool
    key: str = "nifty100"
    constituents: List[Constituent] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.constituents is None:
            self.constituents = [Constituent(symbol=s) for s in self.symbols]

    def name_for(self, symbol: str) -> Optional[str]:
        for c in self.constituents:
            if c.symbol == symbol:
                return c.name
        return None

    @property
    def yahoo_symbols(self) -> List[str]:
        return [f"{s}.NS" for s in self.symbols]

    @property
    def size(self) -> int:
        return len(self.symbols)


def _parse_nse_csv(text: str) -> List["Constituent"]:
    """NSE index CSVs carry Company Name, Industry, Symbol and ISIN Code."""
    reader = csv.DictReader(io.StringIO(text))
    out: List[Constituent] = []
    for row in reader:
        symbol = (row.get("Symbol") or "").strip()
        if not symbol:
            continue
        out.append(
            Constituent(
                symbol=symbol,
                name=(row.get("Company Name") or "").strip() or None,
                industry=(row.get("Industry") or "").strip() or None,
                isin=(row.get("ISIN Code") or "").strip() or None,
            )
        )
    return out


def available_universes() -> List[dict]:
    """What the application can actually populate today, and from where.

    F&O and the full NSE equity list are deliberately absent: NSE does not
    publish them as a stable public CSV, and guessing them would mean inventing
    a universe.
    """
    out = [
        {
            "key": key,
            "name": name,
            "source": "NSE public index CSV",
            "refreshable": True,
            "note": "Falls back to a checked-in NIFTY 50 snapshot if NSE is unreachable.",
        }
        for key, (_file, name) in NSE_INDEX_FILES.items()
    ]
    out.append(
        {
            "key": "watchlist",
            "name": "Watchlist",
            "source": "Your own saved list",
            "refreshable": False,
            "note": "Requires the database to be configured.",
        }
    )
    return out


UNSUPPORTED_UNIVERSES = [
    {
        "key": "fno",
        "name": "F&O stocks",
        "reason": (
            "NSE does not publish a stable public CSV of F&O constituents, and the "
            "market-data provider exposes no derivatives list. Not offered rather "
            "than guessed."
        ),
    },
    {
        "key": "all_nse",
        "name": "All NSE equities",
        "reason": (
            "The full equity master would need roughly 2,000 downloads per scan, well "
            "past the provider's rate limits. Use NIFTY 500 as the widest practical "
            "universe."
        ),
    },
]


def fetch_universe(key: str = "nifty100", timeout: float = 10.0) -> Universe:
    """Constituents for a supported index, preferring NSE's official list."""
    if key not in NSE_INDEX_FILES:
        raise ValueError(f"Unsupported universe: {key}")

    filename, display = NSE_INDEX_FILES[key]
    try:
        with httpx.Client(timeout=timeout, headers=_NSE_HEADERS, follow_redirects=True) as client:
            response = client.get(f"{NSE_CSV_BASE}/{filename}")
            response.raise_for_status()
            constituents = _parse_nse_csv(response.text)
        if len(constituents) >= 20:
            logger.info("Loaded %d %s constituents from NSE", len(constituents), display)
            return Universe(
                symbols=[c.symbol for c in constituents],
                name=display,
                source="NSE index CSV",
                as_of=date.today(),
                is_fallback=False,
                key=key,
                constituents=constituents,
            )
        logger.warning("NSE CSV for %s returned only %d rows; using fallback", key, len(constituents))
    except Exception as exc:  # noqa: BLE001 - any failure falls back, loudly
        logger.warning("Could not fetch NSE constituents for %s (%s); using fallback", key, exc)

    return Universe(
        symbols=list(FALLBACK_SYMBOLS),
        name=f"{display} (fallback: NIFTY 50 snapshot)",
        source="Checked-in snapshot",
        as_of=FALLBACK_AS_OF,
        is_fallback=True,
        key=key,
        constituents=[Constituent(symbol=s) for s in FALLBACK_SYMBOLS],
    )
