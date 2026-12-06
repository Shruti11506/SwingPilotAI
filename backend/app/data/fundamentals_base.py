"""Provider-neutral fundamental, news and corporate-event types (Phase 5, step 8).

Same contract as app.data.base: the provider layer converts whatever a vendor
returns into these plain objects, so every analytical module downstream is pure
Python with no pandas, no network and no vendor quirks.

Two rules hold everywhere in this module:
  * A value that was not retrieved is ``None`` and its name is listed in
    ``missing``. ``None`` never becomes 0.0, and 0.0 never means "unknown".
  * Every object carries its own provenance - source, retrieved time, and the
    reporting period the figures belong to - because a number without those is
    not usable in research.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Literal, Optional

PeriodKind = Literal["annual", "quarterly", "trailing"]

#: The canonical statement vocabulary. Providers map their own row labels onto
#: these names; nothing downstream ever sees a vendor's spelling.
STATEMENT_FIELDS: tuple = (
    # income statement
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "operating_income",
    "ebitda",
    "ebit",
    "pretax_income",
    "net_income",
    "eps_diluted",
    "eps_basic",
    "interest_expense",
    "tax_provision",
    # balance sheet
    "total_assets",
    "total_liabilities",
    "current_liabilities",
    "current_assets",
    "equity",
    "total_debt",
    "long_term_debt",
    "current_debt",
    "cash",
    "invested_capital",
    "shares_diluted",
    # cash flow
    "operating_cash_flow",
    "free_cash_flow",
    "capex",
)

#: Metrics the brief asks for that no free provider supplies for NSE/BSE names.
#: Declared here once so the API, the UI and the report all say the same thing
#: instead of each inventing its own excuse.
UNSUPPORTED_METRICS: Dict[str, str] = {
    "promoter_holding": (
        "Promoter holding is an Indian regulatory disclosure published in NSE/BSE "
        "shareholding-pattern filings. No free structured source exposes it, and "
        "the provider's 'insiders %' is a different, US-defined category - using it "
        "would misreport the number."
    ),
    "promoter_holding_change": (
        "Requires two shareholding-pattern filings, which are not retrievable (see "
        "promoter_holding)."
    ),
    "roce_reported": (
        "ROCE is not published by the provider. SwingPilot computes it from EBIT and "
        "capital employed and labels it as computed, never as reported."
    ),
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- #
# Freshness
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Freshness:
    """How old a payload is, in the words the UI shows (step 8)."""

    retrieved_at: datetime
    data_timestamp: Optional[datetime] = None
    #: Period the figures report on, when the payload is a financial statement.
    reporting_period: Optional[str] = None

    @property
    def age_seconds(self) -> float:
        return max(0.0, (_utcnow() - self.retrieved_at).total_seconds())

    @property
    def label(self) -> str:
        age = self.age_seconds
        if age < 90:
            return "retrieved just now"
        if age < 3600:
            return f"retrieved {int(age // 60)} min ago"
        if age < 86400:
            return f"retrieved {int(age // 3600)} h ago"
        return f"retrieved {int(age // 86400)} d ago"


# --------------------------------------------------------------------------- #
# Reliability
# --------------------------------------------------------------------------- #
#: Source tiers, most to least authoritative (step 4, "news reliability").
SourceTier = Literal[
    "exchange_filing",
    "company_announcement",
    "established_outlet",
    "aggregator",
    "unverified",
]

TIER_RANK: Dict[str, int] = {
    "exchange_filing": 5,
    "company_announcement": 4,
    "established_outlet": 3,
    "aggregator": 2,
    "unverified": 1,
}

TIER_LABEL: Dict[str, str] = {
    "exchange_filing": "Official exchange filing",
    "company_announcement": "Company announcement",
    "established_outlet": "Established news outlet",
    "aggregator": "News aggregator",
    "unverified": "Unverified report",
}


# --------------------------------------------------------------------------- #
# Company profile
# --------------------------------------------------------------------------- #
@dataclass
class CompanyProfile:
    symbol: str
    name: Optional[str] = None
    exchange: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    currency: Optional[str] = None
    market_cap: Optional[float] = None
    shares_outstanding: Optional[float] = None
    website: Optional[str] = None
    business_summary: Optional[str] = None
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)
    missing: List[str] = field(default_factory=list)

    @property
    def display_name(self) -> str:
        return self.name or self.symbol

    @property
    def freshness(self) -> Freshness:
        return Freshness(retrieved_at=self.retrieved_at)


# --------------------------------------------------------------------------- #
# Financial statements
# --------------------------------------------------------------------------- #
@dataclass
class FinancialPeriod:
    """One reporting period. ``values`` keys come from STATEMENT_FIELDS only."""

    end_date: date
    kind: PeriodKind
    values: Dict[str, Optional[float]] = field(default_factory=dict)
    #: Field names the provider did not return for this period.
    missing: List[str] = field(default_factory=list)

    def get(self, name: str) -> Optional[float]:
        value = self.values.get(name)
        if value is None:
            return None
        # A provider that returns NaN must not poison the arithmetic.
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return float(value)

    def has(self, *names: str) -> bool:
        return all(self.get(n) is not None for n in names)

    @property
    def label(self) -> str:
        """FY/quarter wording an Indian reader expects, derived from the date."""
        if self.kind == "trailing":
            return "Trailing 12m"
        year = self.end_date.year
        month = self.end_date.month
        # Indian fiscal year ends in March: Apr-Mar belongs to FY(end year).
        fy = year + 1 if month > 3 else year
        if self.kind == "annual":
            return f"FY{fy}"
        quarter = {4: 1, 5: 1, 6: 1, 7: 2, 8: 2, 9: 2, 10: 3, 11: 3, 12: 3}.get(month, 4)
        return f"Q{quarter} FY{fy}"


@dataclass
class StatementSet:
    """Periods for one statement kind, newest first - the order engines assume."""

    symbol: str
    kind: PeriodKind
    periods: List[FinancialPeriod] = field(default_factory=list)
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)
    #: Stated by the provider layer, e.g. Yahoo's 4-annual / 5-quarterly cap.
    coverage_note: Optional[str] = None
    unavailable_reason: Optional[str] = None

    @property
    def ok(self) -> bool:
        return bool(self.periods)

    @property
    def latest(self) -> Optional[FinancialPeriod]:
        return self.periods[0] if self.periods else None

    def series(self, name: str) -> List[Optional[float]]:
        """One field across periods, newest first, holes preserved as None."""
        return [p.get(name) for p in self.periods]

    def available(self, name: str) -> List[float]:
        """Only the values that exist - for counting, never for period maths."""
        return [v for v in self.series(name) if v is not None]

    @property
    def freshness(self) -> Freshness:
        latest = self.latest
        return Freshness(
            retrieved_at=self.retrieved_at,
            reporting_period=latest.label if latest else None,
        )


@dataclass
class FinancialsBundle:
    """Everything the fundamental engines need for one symbol."""

    symbol: str
    profile: Optional[CompanyProfile] = None
    annual: Optional[StatementSet] = None
    quarterly: Optional[StatementSet] = None
    trailing: Optional[StatementSet] = None
    valuation: Optional["ValuationInputs"] = None
    holdings: Optional["HoldingSnapshot"] = None
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)
    #: Per-section failures. The bundle is usable with sections missing.
    errors: Dict[str, str] = field(default_factory=dict)

    def statements(self, kind: PeriodKind) -> Optional[StatementSet]:
        return {"annual": self.annual, "quarterly": self.quarterly, "trailing": self.trailing}[kind]

    @property
    def has_any_statements(self) -> bool:
        return any(s and s.ok for s in (self.annual, self.quarterly, self.trailing))


# --------------------------------------------------------------------------- #
# Valuation inputs
# --------------------------------------------------------------------------- #
@dataclass
class ValuationInputs:
    """Vendor-reported valuation figures. Ratios are recomputed where possible."""

    symbol: str
    price: Optional[float] = None
    market_cap: Optional[float] = None
    enterprise_value: Optional[float] = None
    trailing_pe: Optional[float] = None
    forward_pe: Optional[float] = None
    price_to_book: Optional[float] = None
    ev_to_ebitda: Optional[float] = None
    trailing_eps: Optional[float] = None
    book_value_per_share: Optional[float] = None
    #: Yahoo's own PEG when present; SwingPilot recomputes from growth it measured.
    reported_peg: Optional[float] = None
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)
    missing: List[str] = field(default_factory=list)


@dataclass
class HoldingSnapshot:
    """Shareholding, with the promoter gap stated rather than papered over."""

    symbol: str
    insiders_pct: Optional[float] = None
    institutions_pct: Optional[float] = None
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)
    #: Always populated: promoter holding is not what 'insiders' measures.
    notes: List[str] = field(default_factory=list)
    unsupported: List[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# News
# --------------------------------------------------------------------------- #
@dataclass
class NewsArticle:
    """One retrieved article, before any analysis."""

    id: str
    title: str
    url: Optional[str] = None
    provider_name: Optional[str] = None
    summary: Optional[str] = None
    published_at: Optional[datetime] = None
    retrieved_at: datetime = field(default_factory=_utcnow)
    source_tier: SourceTier = "aggregator"
    content_type: Optional[str] = None
    tickers: List[str] = field(default_factory=list)
    source: str = ""

    @property
    def age_hours(self) -> Optional[float]:
        if self.published_at is None:
            return None
        return max(0.0, (_utcnow() - self.published_at).total_seconds() / 3600.0)

    @property
    def text(self) -> str:
        """Title plus summary - what the classifier reads."""
        return f"{self.title} {self.summary or ''}".strip()


@dataclass
class NewsFetchResult:
    symbol: str
    articles: List[NewsArticle] = field(default_factory=list)
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)
    providers_tried: List[str] = field(default_factory=list)
    providers_failed: Dict[str, str] = field(default_factory=dict)
    unavailable_reason: Optional[str] = None

    @property
    def ok(self) -> bool:
        return bool(self.articles)


# --------------------------------------------------------------------------- #
# Corporate events
# --------------------------------------------------------------------------- #
EventKind = Literal[
    "earnings",
    "dividend",
    "ex_dividend",
    "split",
    "board_meeting",
    "bonus",
    "rights",
    "merger",
    "acquisition",
    "order",
    "regulatory",
    "other",
]

EventStatus = Literal["confirmed", "estimated", "historical"]

#: Event types the brief lists that no free source supplies as structured data.
UNSUPPORTED_EVENTS: Dict[str, str] = {
    "board_meeting": "Board-meeting intimations are exchange filings; no free structured feed exposes them.",
    "bonus": "Bonus issues appear only in exchange corporate-action filings, which are not retrievable.",
    "rights": "Rights issues appear only in exchange corporate-action filings, which are not retrievable.",
    "merger": "Mergers are disclosed in filings and press releases; they are surfaced through news, not as dated events.",
    "acquisition": "Acquisitions are disclosed in filings and press releases; they are surfaced through news, not as dated events.",
    "order": "Order wins are company announcements; they are surfaced through news, not as dated events.",
    "regulatory": "Regulatory actions are surfaced through news, not as dated events.",
}


@dataclass
class CorporateEvent:
    symbol: str
    kind: EventKind
    event_date: Optional[date]
    title: str
    status: EventStatus = "confirmed"
    detail: Optional[str] = None
    amount: Optional[float] = None
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)

    @property
    def is_upcoming(self) -> bool:
        if self.event_date is None:
            return False
        return self.event_date >= _utcnow().date()

    def days_away(self, today: Optional[date] = None) -> Optional[int]:
        if self.event_date is None:
            return None
        return (self.event_date - (today or _utcnow().date())).days


@dataclass
class EventsFetchResult:
    symbol: str
    events: List[CorporateEvent] = field(default_factory=list)
    source: str = ""
    retrieved_at: datetime = field(default_factory=_utcnow)
    errors: Dict[str, str] = field(default_factory=dict)
    unsupported: Dict[str, str] = field(default_factory=lambda: dict(UNSUPPORTED_EVENTS))

    @property
    def ok(self) -> bool:
        return bool(self.events)


# --------------------------------------------------------------------------- #
# Provider health
# --------------------------------------------------------------------------- #
@dataclass
class ProviderHealth:
    """One provider's state, for the /providers health route (step 8)."""

    key: str
    label: str
    kind: str
    enabled: bool
    configured: bool
    note: str = ""
    last_ok_at: Optional[datetime] = None
    last_error: Optional[str] = None
    calls: int = 0
    failures: int = 0
    rate_limited: int = 0

    @property
    def status(self) -> str:
        if not self.enabled:
            return "disabled"
        if not self.configured:
            return "not_configured"
        if self.calls and self.failures >= self.calls:
            return "failing"
        if self.failures:
            return "degraded"
        return "ok" if self.calls else "idle"
