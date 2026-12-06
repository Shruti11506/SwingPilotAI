"""Fundamental analysis service and agent tool surface (Phase 5, step 9).

Structured arguments in, structured dataclasses out, no UI dependency and no
model in the path - the same contract as technical_service.

Caching follows the Phase 2 lesson the hard way: every key is scoped by the
provider that produced the data. A process-wide cache keyed only by symbol let
a starved provider serve another provider's figures once already in this
project, reported beside an "unavailable" source label. It will not happen
again here.
"""

from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings
from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.data.cache import market_cache
from app.data.fundamentals_base import (
    CompanyProfile,
    FinancialsBundle,
    Freshness,
    PeriodKind,
    StatementSet,
    ValuationInputs,
)
from app.data.providers import provider_registry
from app.data.yahoo_fundamentals import YahooFundamentalsProvider
from app.fundamentals.compare import (
    FundamentalComparison,
    FundamentalSubject,
    compare_fundamentals,
)
from app.fundamentals.metrics import (
    MetricValue,
    growth_metric,
    growth_metrics,
    metric_table,
    period_metrics,
    series_for,
)
from app.fundamentals.quality import QualityAssessment, assess_quality
from app.fundamentals.redflags import RedFlagReport, detect_red_flags
from app.fundamentals.trends import TrendFinding, analyse_trends
from app.fundamentals.valuation import ValuationAssessment, assess_valuation

logger = get_logger(__name__)

SUPPORTED_KINDS: Tuple[PeriodKind, ...] = ("annual", "quarterly", "trailing")

#: Ratio series the quarterly-trend panel charts.
TREND_RATIOS = ("operating_margin", "net_margin", "roe", "roce", "debt_to_equity", "cash_conversion")


class FundamentalService:
    def __init__(self, provider: Optional[YahooFundamentalsProvider] = None) -> None:
        self.provider = provider or YahooFundamentalsProvider(retries=settings.PROVIDER_RETRIES)
        self._provider_id = getattr(self.provider, "key", type(self.provider).__name__)
        provider_registry.register(
            key=self._provider_id,
            label=getattr(self.provider, "label", self._provider_id),
            kind="fundamentals", enabled=True, configured=True,
            note=(
                "Statements, profile, valuation inputs and dated corporate events. Serves at "
                "most 4 annual and 5 quarterly periods."
            ),
        )

    # -- plumbing ------------------------------------------------------------
    def yahoo_symbol(self, symbol: str) -> str:
        symbol = symbol.strip().upper()
        if symbol.startswith("^") or "." in symbol:
            return symbol
        return f"{symbol}.NS"

    def _key(self, *parts: str) -> str:
        """Provider-scoped cache key. Never shared across providers."""
        return "fund:" + self._provider_id + ":" + ":".join(parts)

    def _bundle(self, symbol: str, refresh: bool = False) -> FinancialsBundle:
        wanted = self.yahoo_symbol(symbol)
        key = self._key("bundle", wanted)
        if refresh:
            market_cache.invalidate(key)
        else:
            cached = market_cache.get(key)
            if cached is not None:
                return cached

        try:
            bundle = self.provider.fetch_bundle(wanted)
        except RateLimited as exc:
            provider_registry.record_failure(self._provider_id, str(exc), rate_limited=True)
            raise
        except DataUnavailable as exc:
            provider_registry.record_failure(self._provider_id, str(exc))
            raise

        provider_registry.record_success(self._provider_id)
        market_cache.set(key, bundle, settings.FUNDAMENTALS_CACHE_TTL)
        return bundle

    def _statements(
        self, symbol: str, kind: PeriodKind, refresh: bool = False
    ) -> Optional[StatementSet]:
        if kind not in SUPPORTED_KINDS:
            raise ValueError(
                f"Unsupported period kind '{kind}'. Supported: {', '.join(SUPPORTED_KINDS)}."
            )
        return self._bundle(symbol, refresh).statements(kind)

    # -- tool 1: company profile --------------------------------------------
    def get_company_profile(self, symbol: str, refresh: bool = False) -> CompanyProfile:
        bundle = self._bundle(symbol, refresh)
        if bundle.profile is None:
            raise DataUnavailable(
                f"No company profile was returned for {self.yahoo_symbol(symbol)}: "
                f"{bundle.errors.get('profile') or bundle.errors.get('info') or 'unknown reason'}"
            )
        return bundle.profile

    # -- tool 2: financial statements ---------------------------------------
    def get_financial_statements(
        self, symbol: str, kind: PeriodKind = "annual", refresh: bool = False
    ) -> StatementSet:
        statements = self._statements(symbol, kind, refresh)
        if statements is None:
            raise DataUnavailable(
                f"The {kind} statement set was not retrieved for "
                f"{self.yahoo_symbol(symbol)}."
            )
        return statements

    # -- tool 3: fundamental metrics ----------------------------------------
    def get_fundamental_metrics(
        self, symbol: str, kind: PeriodKind = "annual", refresh: bool = False
    ) -> Dict[str, object]:
        statements = self.get_financial_statements(symbol, kind, refresh)
        return {
            "symbol": self.yahoo_symbol(symbol),
            "kind": kind,
            "period": statements.latest.label if statements.latest else None,
            "coverage_note": statements.coverage_note,
            "source": statements.source,
            "freshness": statements.freshness,
            "metrics": period_metrics(statements.latest),
            "growth": growth_metrics(statements),
            "ratio_series": metric_table(statements, TREND_RATIOS),
            "statement_series": {
                field_name: series_for(statements, field_name)
                for field_name in (
                    "revenue", "net_income", "operating_income", "ebitda", "eps_diluted",
                    "total_debt", "cash", "operating_cash_flow", "free_cash_flow", "equity",
                )
            },
            "unavailable_reason": statements.unavailable_reason,
        }

    # -- tool 4: financial trend analysis -----------------------------------
    def analyze_financial_trends(
        self, symbol: str, kind: PeriodKind = "annual", refresh: bool = False
    ) -> List[TrendFinding]:
        return analyse_trends(self._statements(symbol, kind, refresh))

    # -- tool 5: company quality --------------------------------------------
    def assess_company_quality(
        self, symbol: str, kind: PeriodKind = "annual", refresh: bool = False
    ) -> QualityAssessment:
        statements = self._statements(symbol, kind, refresh)
        return assess_quality(
            self.yahoo_symbol(symbol), statements, analyse_trends(statements)
        )

    # -- tool 6: red flags ---------------------------------------------------
    def detect_financial_red_flags(
        self, symbol: str, kind: PeriodKind = "annual", refresh: bool = False
    ) -> RedFlagReport:
        statements = self._statements(symbol, kind, refresh)
        return detect_red_flags(
            self.yahoo_symbol(symbol), statements, analyse_trends(statements)
        )

    # -- tool 7: valuation ---------------------------------------------------
    def analyze_valuation(
        self,
        symbol: str,
        peers: Optional[Sequence[str]] = None,
        price_history: Optional[Sequence[Tuple[date, float]]] = None,
        refresh: bool = False,
    ) -> ValuationAssessment:
        bundle = self._bundle(symbol, refresh)
        statements = bundle.annual
        growth = growth_metric(statements, "net_income", "Net profit") if statements else None

        peer_valuations: Dict[str, ValuationInputs] = {}
        for peer in peers or ():
            peer_symbol = self.yahoo_symbol(peer)
            if peer_symbol == self.yahoo_symbol(symbol):
                continue
            try:
                peer_bundle = self._bundle(peer, refresh=False)
            except RateLimited:
                # Stop asking rather than hammer a limiter; report what we have.
                logger.warning("Rate limited while fetching peer %s; peer set truncated", peer)
                break
            except DataUnavailable as exc:
                logger.debug("Peer %s unavailable: %s", peer, exc)
                continue
            if peer_bundle.valuation is not None:
                peer_valuations[peer_symbol] = peer_bundle.valuation

        return assess_valuation(
            symbol=self.yahoo_symbol(symbol), valuation=bundle.valuation,
            statements=statements, earnings_growth=growth, price_history=price_history,
            peer_valuations=peer_valuations or None,
        )

    # -- tool 13: fundamental comparison ------------------------------------
    def compare_fundamentals(
        self, symbols: Sequence[str], kind: PeriodKind = "annual"
    ) -> FundamentalComparison:
        if len(symbols) < 2:
            raise ValueError("Comparison needs at least two symbols.")
        if len(symbols) > 8:
            raise ValueError(
                f"{len(symbols)} symbols requested; the limit is 8 because each one is a "
                f"separate provider fetch and more would risk a rate limit that fails them all."
            )

        subjects: List[FundamentalSubject] = []
        for symbol in symbols:
            wanted = self.yahoo_symbol(symbol)
            try:
                bundle = self._bundle(symbol)
            except RateLimited as exc:
                subjects.append(FundamentalSubject(symbol=wanted, error=f"rate limited: {exc}"))
                continue
            except DataUnavailable as exc:
                subjects.append(FundamentalSubject(symbol=wanted, error=str(exc)))
                continue

            statements = bundle.statements(kind)
            trends = analyse_trends(statements)
            red_flags = detect_red_flags(wanted, statements, trends)
            subjects.append(
                FundamentalSubject(
                    symbol=wanted,
                    name=bundle.profile.name if bundle.profile else None,
                    quality=assess_quality(wanted, statements, trends),
                    valuation=assess_valuation(
                        symbol=wanted, valuation=bundle.valuation, statements=bundle.annual,
                        earnings_growth=growth_metric(bundle.annual, "net_income", "Net profit")
                        if bundle.annual
                        else None,
                    ),
                    metrics=period_metrics(statements.latest) if statements and statements.ok else {},
                    growth=growth_metrics(statements),
                    red_flag_counts=red_flags.counts(),
                )
            )
        return compare_fundamentals(subjects)

    # -- shared by the research service -------------------------------------
    def bundle_for_research(self, symbol: str, refresh: bool = False) -> FinancialsBundle:
        return self._bundle(symbol, refresh)

    def freshness_map(self, bundle: FinancialsBundle) -> Dict[str, Freshness]:
        out: Dict[str, Freshness] = {}
        if bundle.profile is not None:
            out["company profile"] = bundle.profile.freshness
        for kind in SUPPORTED_KINDS:
            statements = bundle.statements(kind)
            if statements is not None and statements.ok:
                out[f"{kind} statements"] = statements.freshness
        return out

    def unsupported_metrics(self) -> Dict[str, str]:
        return self.provider.unsupported_metrics()
