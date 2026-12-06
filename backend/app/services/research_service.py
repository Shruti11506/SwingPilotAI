"""Research orchestration service (Phase 5, steps 6, 7 and 9).

This is the service the future AI orchestrator will call. It fetches once and
shares the result across the three views, so a full report costs one set of
provider calls rather than three.

Partial failure is the normal case and is handled as such: each section is
attempted independently, a section that fails records why, and the report is
still produced with that reason in it. The only hard failure is a symbol for
which nothing at all could be retrieved.
"""

from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings
from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.data.fundamentals_base import Freshness
from app.fundamentals.metrics import growth_metric, growth_metrics, period_metrics
from app.fundamentals.quality import assess_quality
from app.fundamentals.redflags import detect_red_flags
from app.fundamentals.trends import analyse_trends
from app.fundamentals.valuation import assess_valuation
from app.research import ai, narrative
from app.research.combined import (
    CombinedIntelligence,
    build_combined,
    fundamental_view,
    news_view,
    technical_view,
)
from app.research.report import StockResearchReport, build_research_report
from app.services.fundamental_service import FundamentalService
from app.services.news_service import NewsService
from app.services.technical_service import TechnicalService

logger = get_logger(__name__)


class ResearchService:
    def __init__(
        self,
        fundamental: Optional[FundamentalService] = None,
        news: Optional[NewsService] = None,
        technical: Optional[TechnicalService] = None,
    ) -> None:
        self.fundamental = fundamental or FundamentalService()
        self.news = news or NewsService()
        self.technical = technical or TechnicalService()

    def yahoo_symbol(self, symbol: str) -> str:
        return self.fundamental.yahoo_symbol(symbol)

    # -- gathering -----------------------------------------------------------
    def _gather(
        self, symbol: str, kind: str = "annual", refresh: bool = False
    ) -> Dict[str, object]:
        """Fetch every section once, recording per-section failure reasons."""
        wanted = self.yahoo_symbol(symbol)
        errors: Dict[str, str] = {}

        bundle = None
        try:
            bundle = self.fundamental.bundle_for_research(symbol, refresh)
        except RateLimited as exc:
            errors["fundamentals"] = f"rate limited: {exc}"
        except DataUnavailable as exc:
            errors["fundamentals"] = str(exc)

        technical_report = None
        price_history: List[Tuple[date, float]] = []
        try:
            technical_report = self.technical.analyze_stock(symbol)
            price_history = [(bar.day, bar.close) for bar in technical_report.candles]
        except RateLimited as exc:
            errors["technical"] = f"rate limited: {exc}"
        except (DataUnavailable, ValueError) as exc:
            errors["technical"] = str(exc)

        profile = bundle.profile if bundle else None
        statements = bundle.statements(kind) if bundle else None  # type: ignore[arg-type]
        annual = bundle.annual if bundle else None
        company_name = profile.name if profile else None
        market_cap = profile.market_cap if profile else None
        annual_revenue = None
        if annual is not None and annual.ok and annual.latest is not None:
            annual_revenue = annual.latest.get("revenue")

        grouped = None
        news_fetch = None
        try:
            grouped, news_fetch = self.news.analyze_news_impact(
                symbol=symbol, company_name=company_name, market_cap=market_cap,
                annual_revenue=annual_revenue, price_history=price_history,
                sector=profile.sector if profile else None, refresh=refresh,
            )
        except RateLimited as exc:
            errors["news"] = f"rate limited: {exc}"
        except DataUnavailable as exc:
            errors["news"] = str(exc)

        events = None
        try:
            events = self.news.get_upcoming_events(symbol, refresh=refresh)
        except RateLimited as exc:
            errors["events"] = f"rate limited: {exc}"
        except DataUnavailable as exc:
            errors["events"] = str(exc)

        if bundle is None and technical_report is None:
            raise DataUnavailable(
                f"Nothing could be retrieved for {wanted}. "
                + "; ".join(f"{k}: {v}" for k, v in errors.items())
            )

        trends = analyse_trends(statements)
        quality = assess_quality(wanted, statements, trends) if statements is not None else None
        red_flags = (
            detect_red_flags(wanted, statements, trends) if statements is not None else None
        )
        valuation = (
            assess_valuation(
                symbol=wanted, valuation=bundle.valuation if bundle else None,
                statements=annual,
                earnings_growth=growth_metric(annual, "net_income", "Net profit") if annual else None,
                price_history=price_history,
            )
            if bundle is not None
            else None
        )

        return {
            "symbol": wanted,
            "bundle": bundle,
            "profile": profile,
            "statements": statements,
            "trends": trends,
            "quality": quality,
            "red_flags": red_flags,
            "valuation": valuation,
            "technical_report": technical_report,
            "grouped": grouped,
            "news_fetch": news_fetch,
            "events": events,
            "errors": errors,
            "company_name": company_name,
            "price_history": price_history,
        }

    # -- combined intelligence (step 6) -------------------------------------
    def get_combined_intelligence(
        self, symbol: str, kind: str = "annual", refresh: bool = False
    ) -> CombinedIntelligence:
        gathered = self._gather(symbol, kind, refresh)
        statements = gathered["statements"]
        return build_combined(
            symbol=str(gathered["symbol"]),
            name=gathered["company_name"],  # type: ignore[arg-type]
            technical=technical_view(
                gathered["technical_report"], gathered["errors"].get("technical")  # type: ignore[union-attr]
            ),
            fundamental=fundamental_view(
                quality=gathered["quality"],  # type: ignore[arg-type]
                metrics=period_metrics(statements.latest) if statements is not None and statements.ok else {},  # type: ignore[union-attr]
                growth=growth_metrics(statements),  # type: ignore[arg-type]
                valuation=gathered["valuation"],  # type: ignore[arg-type]
                red_flags=gathered["red_flags"],  # type: ignore[arg-type]
                unavailable_reason=gathered["errors"].get("fundamentals"),  # type: ignore[union-attr]
            ),
            news=news_view(
                deduped=gathered["grouped"],  # type: ignore[arg-type]
                events=gathered["events"],  # type: ignore[arg-type]
                article_count=len(gathered["news_fetch"].articles) if gathered["news_fetch"] else 0,  # type: ignore[union-attr]
                unavailable_reason=(
                    gathered["errors"].get("news")  # type: ignore[union-attr]
                    or (gathered["news_fetch"].unavailable_reason if gathered["news_fetch"] else None)  # type: ignore[union-attr]
                ),
            ),
        )

    # -- tool 12: the full research report (step 7) -------------------------
    def get_stock_research_report(
        self,
        symbol: str,
        kind: str = "annual",
        refresh: bool = False,
        peers: Optional[Sequence[str]] = None,
        use_ai: Optional[bool] = None,
    ) -> StockResearchReport:
        gathered = self._gather(symbol, kind, refresh)
        statements = gathered["statements"]
        bundle = gathered["bundle"]
        errors: Dict[str, str] = gathered["errors"]  # type: ignore[assignment]

        valuation = gathered["valuation"]
        if peers:
            # Peer comparison is a separate, more expensive fetch, so it only
            # happens when peers are actually requested.
            try:
                valuation = self.fundamental.analyze_valuation(
                    symbol, peers=peers, price_history=gathered["price_history"]  # type: ignore[arg-type]
                )
            except RateLimited as exc:
                errors["peers"] = f"rate limited while fetching peers: {exc}"
            except DataUnavailable as exc:
                errors["peers"] = str(exc)

        combined = build_combined(
            symbol=str(gathered["symbol"]),
            name=gathered["company_name"],  # type: ignore[arg-type]
            technical=technical_view(gathered["technical_report"], errors.get("technical")),
            fundamental=fundamental_view(
                quality=gathered["quality"],  # type: ignore[arg-type]
                metrics=period_metrics(statements.latest) if statements is not None and statements.ok else {},  # type: ignore[union-attr]
                growth=growth_metrics(statements),  # type: ignore[arg-type]
                valuation=valuation,  # type: ignore[arg-type]
                red_flags=gathered["red_flags"],  # type: ignore[arg-type]
                unavailable_reason=errors.get("fundamentals"),
            ),
            news=news_view(
                deduped=gathered["grouped"],  # type: ignore[arg-type]
                events=gathered["events"],  # type: ignore[arg-type]
                article_count=len(gathered["news_fetch"].articles) if gathered["news_fetch"] else 0,  # type: ignore[union-attr]
                unavailable_reason=(
                    errors.get("news")
                    or (gathered["news_fetch"].unavailable_reason if gathered["news_fetch"] else None)  # type: ignore[union-attr]
                ),
            ),
        )

        freshness: Dict[str, Freshness] = (
            self.fundamental.freshness_map(bundle) if bundle is not None else {}  # type: ignore[arg-type]
        )
        report = build_research_report(
            symbol=str(gathered["symbol"]),
            profile=gathered["profile"],  # type: ignore[arg-type]
            trends=gathered["trends"],  # type: ignore[arg-type]
            quality=gathered["quality"],  # type: ignore[arg-type]
            red_flags=gathered["red_flags"],  # type: ignore[arg-type]
            valuation=valuation,  # type: ignore[arg-type]
            combined=combined,
            news=gathered["grouped"],  # type: ignore[arg-type]
            news_unavailable=(
                errors.get("news")
                or (gathered["news_fetch"].unavailable_reason if gathered["news_fetch"] else None)  # type: ignore[union-attr]
            ),
            events=gathered["events"],  # type: ignore[arg-type]
            holdings=bundle.holdings if bundle is not None else None,  # type: ignore[union-attr]
            statement_coverage=statements.coverage_note if statements is not None else None,  # type: ignore[union-attr]
            provider_errors={**(bundle.errors if bundle is not None else {}), **errors},  # type: ignore[union-attr]
            freshness=freshness,
            news_derived_events=(
                self.news.news_derived_events(gathered["grouped"])  # type: ignore[arg-type]
                if gathered["grouped"] is not None
                else []
            ),
        )

        # Optional AI interpretation. Off unless configured; failure leaves the
        # deterministic text in place and records why.
        wants_ai = settings.ai_configured if use_ai is None else bool(use_ai)
        if wants_ai and settings.ai_configured:
            context = narrative.grounding_context(
                combined=combined,
                trends=gathered["trends"],  # type: ignore[arg-type]
                quality=gathered["quality"],  # type: ignore[arg-type]
                red_flags=gathered["red_flags"],  # type: ignore[arg-type]
                valuation=valuation,  # type: ignore[arg-type]
                news_groups=gathered["grouped"].groups if gathered["grouped"] else [],  # type: ignore[union-attr]
            )
            result = ai.interpret(str(gathered["symbol"]), context)
            report.conclusion.ai_summary = result.summary
            report.conclusion.ai_status = result.status
        else:
            status = ai.ai_status()
            report.conclusion.ai_status = (
                str(status["note"])
                if use_ai is None
                else (
                    "AI interpretation was requested but is not configured, so the "
                    "deterministic explanations are shown. " + str(status["note"])
                    if use_ai
                    else "AI interpretation was not requested; explanations are deterministic."
                )
            )
        return report
