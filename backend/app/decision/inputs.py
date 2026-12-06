"""The inputs the Phase 6 decision engines consume (sections 1, 2 and 16).

Every engine in this package is pure Python and takes already-computed analysis
from Phases 2-5. Nothing here fetches, and nothing here imports pandas,
pydantic or yfinance - the service layer does the fetching and fills these in.

That boundary is the reason the decision rules can be tested exhaustively
against constructed scenarios rather than against whatever the market did
today, and it is what lets the future Orchestrator call these engines directly.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Optional

from app.news.events import EventIntelligence
from app.research.combined import FundamentalView, NewsView
from app.technical.report import TechnicalReport

#: Horizons a swing trade is planned over. Anything shorter is intraday, which
#: this project does not support, and anything longer is not a swing trade.
HORIZONS = ("1w", "2w", "1m", "3m")

#: How the user wants risk treated. It changes thresholds, never arithmetic.
RISK_PREFERENCES = ("low", "moderate", "high")


@dataclass
class MarketContext:
    """Phase 2's market picture, flattened into what the rules actually read.

    Filled by the service from the market overview. Every field is optional
    because a starved provider must produce "unknown", not a neutral-looking
    default - a missing regime is not a neutral regime.
    """

    regime: Optional[str] = None               # strong_bull | bull | neutral | bear | strong_bear
    regime_label: Optional[str] = None
    regime_score: Optional[float] = None       # -1..+1
    regime_confidence: Optional[float] = None  # 0..1
    posture: Optional[str] = None              # aggressive | selective | defensive | no_edge
    posture_detail: Optional[str] = None
    benchmark_name: Optional[str] = None
    benchmark_trend: Optional[str] = None
    benchmark_change_pct: Optional[float] = None
    breadth_advancing_pct: Optional[float] = None
    breadth_above_ema50_pct: Optional[float] = None
    breadth_source: Optional[str] = None
    volatility_state: Optional[str] = None
    volatility_percentile: Optional[float] = None
    volatility_override: bool = False
    #: The stock's own sector, as Phase 2 ranked it.
    sector_key: Optional[str] = None
    sector_name: Optional[str] = None
    sector_rotation: Optional[str] = None      # leading | improving | weakening | lagging
    sector_rank: Optional[int] = None
    sector_count: Optional[int] = None
    sector_relative_strength_1m: Optional[float] = None
    as_of: Optional[date] = None
    unavailable_reason: Optional[str] = None
    limitations: List[str] = field(default_factory=list)

    @property
    def available(self) -> bool:
        return self.regime is not None and self.unavailable_reason is None

    @property
    def direction_is_supportive(self) -> bool:
        """A bull or strong-bull regime with no volatility override."""
        return self.regime in ("bull", "strong_bull") and not self.volatility_override

    @property
    def regime_is_hostile(self) -> bool:
        """A bear regime, or a volatility override, is hostile to a long swing."""
        return self.regime in ("bear", "strong_bear") or self.volatility_override


@dataclass
class LiquidityContext:
    """Whether the stock can actually be traded in the size implied.

    Separate from volume analysis: Phase 4 asks whether volume confirms the
    move, this asks whether an order can be filled without moving the price.
    """

    avg_traded_value_20d: Optional[float] = None
    avg_volume_20d: Optional[float] = None
    unavailable_reason: Optional[str] = None


@dataclass
class UserPreferences:
    """Section 11's inputs. Every one is optional and none changes arithmetic."""

    capital: Optional[float] = None
    horizon: str = "2w"
    risk_preference: str = "moderate"
    max_positions: Optional[int] = None
    preferred_sectors: List[str] = field(default_factory=list)
    excluded_symbols: List[str] = field(default_factory=list)
    existing_positions: List[str] = field(default_factory=list)
    max_acceptable_loss: Optional[float] = None

    def normalised(self) -> "UserPreferences":
        """Upper-case the symbol lists and clamp the enumerations."""
        return UserPreferences(
            capital=self.capital if (self.capital or 0) > 0 else None,
            horizon=self.horizon if self.horizon in HORIZONS else "2w",
            risk_preference=(
                self.risk_preference if self.risk_preference in RISK_PREFERENCES else "moderate"
            ),
            max_positions=self.max_positions if (self.max_positions or 0) > 0 else None,
            preferred_sectors=[s.strip().lower() for s in self.preferred_sectors if s.strip()],
            excluded_symbols=[s.strip().upper() for s in self.excluded_symbols if s.strip()],
            existing_positions=[s.strip().upper() for s in self.existing_positions if s.strip()],
            max_acceptable_loss=(
                self.max_acceptable_loss if (self.max_acceptable_loss or 0) > 0 else None
            ),
        )


@dataclass
class DecisionInputs:
    """Everything one decision is made from, with per-section failures kept.

    A section that could not be retrieved is ``None`` and its reason sits in
    ``errors``. No engine downstream treats a missing section as a neutral one.
    """

    symbol: str
    name: Optional[str] = None
    exchange: str = "NSE"
    sector: Optional[str] = None
    technical: Optional[TechnicalReport] = None
    fundamental: Optional[FundamentalView] = None
    news: Optional[NewsView] = None
    events: Optional[EventIntelligence] = None
    market: MarketContext = field(default_factory=MarketContext)
    liquidity: LiquidityContext = field(default_factory=LiquidityContext)
    preferences: UserPreferences = field(default_factory=UserPreferences)
    errors: Dict[str, str] = field(default_factory=dict)
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # -- convenience readers, each refusing to invent a value ---------------
    @property
    def price(self) -> Optional[float]:
        return self.technical.price if self.technical else None

    @property
    def technical_available(self) -> bool:
        return (
            self.technical is not None
            and self.technical.status in ("ok", "degraded")
            and self.technical.price is not None
        )

    @property
    def data_degraded(self) -> bool:
        return self.technical is not None and self.technical.status == "degraded"

    @property
    def display_name(self) -> str:
        return self.name or self.symbol
