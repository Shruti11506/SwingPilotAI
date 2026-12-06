"""News and corporate-event service (Phase 5, steps 4, 5 and 9).

Provider order is deliberate: the market-data vendor's own ticker feed first
(already a dependency, no key, no new terms to accept), then any RSS feeds the
operator has configured. Results are merged and deduplicated across providers,
so the same story carried by Yahoo and by a configured feed is one event.

When every provider comes back empty the result says so, with each provider's
reason. "No news" is never reported as a quiet week - the distinction between
"nothing happened" and "nothing was retrieved" is the whole point.
"""

from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings
from app.core.logging import get_logger
from app.core.market_config import SECTORS
from app.data.base import DataUnavailable, RateLimited
from app.data.cache import market_cache
from app.data.fundamentals_base import EventsFetchResult, NewsArticle, NewsFetchResult
from app.data.providers import provider_registry
from app.data.rss_news import RssNewsProvider
from app.data.yahoo_fundamentals import YahooFundamentalsProvider
from app.news.analyze import CompanyContext, NewsAnalysis, analyse_article
from app.news.dedupe import DedupeResult, group_events
from app.news.events import EventIntelligence, build_event_intelligence, events_from_news
from app.news.relevance import company_tokens, is_relevant

logger = get_logger(__name__)


class NewsService:
    def __init__(
        self,
        provider: Optional[YahooFundamentalsProvider] = None,
        rss: Optional[RssNewsProvider] = None,
    ) -> None:
        self.provider = provider or YahooFundamentalsProvider(retries=settings.PROVIDER_RETRIES)
        self.rss = rss or RssNewsProvider(
            feeds=settings.news_rss_feeds, timeout=settings.NEWS_HTTP_TIMEOUT
        )
        self._provider_id = getattr(self.provider, "key", type(self.provider).__name__)

        provider_registry.register(
            key=f"{self._provider_id}_news", label="Yahoo Finance ticker news", kind="news",
            enabled=True, configured=True,
            note=(
                "Locale dependent. Yahoo serves no ticker news for some regions, so an empty "
                "result is a real outcome and is reported as unavailable."
            ),
        )
        provider_registry.register(
            key=self.rss.key, label=self.rss.label, kind="news",
            enabled=True, configured=self.rss.configured,
            note=(
                f"{len(self.rss.feeds)} feed(s) configured."
                if self.rss.configured
                else "No feeds configured. Set NEWS_RSS_FEEDS to feeds you have confirmed you "
                     "may consume; SwingPilot ships none."
            ),
        )

    def yahoo_symbol(self, symbol: str) -> str:
        symbol = symbol.strip().upper()
        if symbol.startswith("^") or "." in symbol:
            return symbol
        return f"{symbol}.NS"

    def _key(self, *parts: str) -> str:
        return "news:" + self._provider_id + ":" + ":".join(parts)

    # -- tool 8: company news -----------------------------------------------
    def get_company_news(
        self,
        symbol: str,
        company_name: Optional[str] = None,
        limit: Optional[int] = None,
        refresh: bool = False,
    ) -> NewsFetchResult:
        wanted = self.yahoo_symbol(symbol)
        limit = limit or settings.NEWS_MAX_ARTICLES
        key = self._key("company", wanted, str(limit), company_name or "-")
        if refresh:
            market_cache.invalidate(key)
        else:
            cached = market_cache.get(key)
            if cached is not None:
                return cached

        merged = NewsFetchResult(symbol=wanted, source="merged")
        reasons: List[str] = []

        try:
            primary = self.provider.fetch_news(wanted, count=limit)
            merged.providers_tried.append(f"{self._provider_id}_news")
            merged.articles.extend(primary.articles)
            merged.providers_failed.update(primary.providers_failed)
            if primary.unavailable_reason:
                reasons.append(f"Yahoo: {primary.unavailable_reason}")
            if primary.articles:
                provider_registry.record_success(f"{self._provider_id}_news")
            else:
                provider_registry.record_failure(
                    f"{self._provider_id}_news",
                    primary.unavailable_reason or "returned no articles",
                )
        except RateLimited as exc:
            provider_registry.record_failure(f"{self._provider_id}_news", str(exc), rate_limited=True)
            reasons.append(f"Yahoo: {exc}")
            merged.providers_failed[f"{self._provider_id}_news"] = str(exc)
        except DataUnavailable as exc:
            provider_registry.record_failure(f"{self._provider_id}_news", str(exc))
            reasons.append(f"Yahoo: {exc}")
            merged.providers_failed[f"{self._provider_id}_news"] = str(exc)

        if self.rss.configured:
            try:
                secondary = self.rss.fetch_news(wanted, company_name=company_name, count=limit)
                merged.providers_tried.append(self.rss.key)
                merged.articles.extend(secondary.articles)
                merged.providers_failed.update(secondary.providers_failed)
                if secondary.unavailable_reason:
                    reasons.append(f"RSS: {secondary.unavailable_reason}")
                if secondary.articles:
                    provider_registry.record_success(self.rss.key)
                else:
                    provider_registry.record_failure(
                        self.rss.key, secondary.unavailable_reason or "no matching articles"
                    )
            except Exception as exc:  # noqa: BLE001 - a feed failure must not sink Yahoo's results
                provider_registry.record_failure(self.rss.key, f"{type(exc).__name__}: {exc}")
                reasons.append(f"RSS: {type(exc).__name__}: {exc}")
        else:
            # Not configured: the provider short-circuits without a network call,
            # and its own wording is reused so the reason is stated in one place.
            reasons.append(f"RSS: {self.rss.fetch_news(wanted).unavailable_reason}")
            merged.providers_tried.append(f"{self.rss.key} (not configured)")

        # Identical URLs across providers are the same fetch, not two sources.
        seen: Dict[str, None] = {}
        unique: List[NewsArticle] = []
        for article in merged.articles:
            identity = article.url or article.id
            if identity in seen:
                continue
            seen[identity] = None
            unique.append(article)
        merged.articles = unique

        if not merged.articles:
            merged.unavailable_reason = (
                f"No company news could be retrieved for {wanted}. "
                + " | ".join(reasons)
                + " This means nothing was retrieved, not that the company had no news."
            )

        market_cache.set(key, merged, settings.NEWS_CACHE_TTL)
        return merged

    # -- tool 9: news impact analysis ---------------------------------------
    def analyze_news_impact(
        self,
        symbol: str,
        company_name: Optional[str] = None,
        market_cap: Optional[float] = None,
        annual_revenue: Optional[float] = None,
        price_history: Optional[Sequence[Tuple[date, float]]] = None,
        sector: Optional[str] = None,
        limit: Optional[int] = None,
        refresh: bool = False,
    ) -> Tuple[DedupeResult, NewsFetchResult]:
        """Analysed and grouped news. Returns the grouping plus the raw fetch."""
        fetched = self.get_company_news(symbol, company_name, limit, refresh)
        context = CompanyContext(
            symbol=self.yahoo_symbol(symbol), company_name=company_name,
            market_cap=market_cap, annual_revenue=annual_revenue,
            price_history=tuple(price_history or ()), sector=sector,
        )
        analyses: List[NewsAnalysis] = [
            analyse_article(article, context) for article in fetched.articles
        ]
        return group_events(analyses), fetched

    # -- tool 10: upcoming corporate events ---------------------------------
    def get_upcoming_events(
        self, symbol: str, refresh: bool = False, today: Optional[date] = None
    ) -> EventIntelligence:
        wanted = self.yahoo_symbol(symbol)
        key = self._key("events", wanted)
        if refresh:
            market_cache.invalidate(key)

        fetched: Optional[EventsFetchResult] = None if refresh else market_cache.get(key)
        if fetched is None:
            try:
                fetched = self.provider.fetch_events(wanted)
                provider_registry.record_success(self._provider_id)
                market_cache.set(key, fetched, settings.EVENTS_CACHE_TTL)
            except RateLimited as exc:
                provider_registry.record_failure(self._provider_id, str(exc), rate_limited=True)
                raise
            except DataUnavailable as exc:
                provider_registry.record_failure(self._provider_id, str(exc))
                fetched = EventsFetchResult(symbol=wanted, source="unavailable")
                fetched.errors["fetch"] = str(exc)

        return build_event_intelligence(fetched, today=today)

    # -- tool 11: sector news -----------------------------------------------
    def get_sector_news(
        self, sector_key: str, limit: Optional[int] = None, refresh: bool = False
    ) -> Tuple[DedupeResult, NewsFetchResult]:
        """Sector news, via the sector index symbol and any configured feeds.

        There is no sector news endpoint. What exists is the index's own ticker
        feed, which is usually thin, and market-wide feeds filtered on the
        sector's name. Both are tried and the result says which produced what.
        """
        spec = next((s for s in SECTORS if s.key == sector_key), None)
        if spec is None:
            raise ValueError(
                f"Unknown sector '{sector_key}'. Known: {', '.join(s.key for s in SECTORS)}."
            )

        limit = limit or settings.NEWS_MAX_ARTICLES
        key = self._key("sector", sector_key, str(limit))
        if refresh:
            market_cache.invalidate(key)
        cached = market_cache.get(key) if not refresh else None
        if cached is not None:
            fetched = cached
        else:
            fetched = NewsFetchResult(symbol=spec.symbol, source="merged")
            reasons: List[str] = []
            try:
                primary = self.provider.fetch_news(spec.symbol, count=limit)
                fetched.providers_tried.append(f"{self._provider_id}_news")
                fetched.articles.extend(primary.articles)
                if primary.unavailable_reason:
                    reasons.append(
                        f"index feed for {spec.symbol}: {primary.unavailable_reason}"
                    )
            except (RateLimited, DataUnavailable) as exc:
                reasons.append(f"index feed for {spec.symbol}: {exc}")
                fetched.providers_failed[f"{self._provider_id}_news"] = str(exc)

            if self.rss.configured:
                tokens = [spec.name.lower()] + [
                    w for w in spec.name.lower().split() if len(w) >= 4
                ]
                try:
                    # The RSS provider filters on company tokens, so sector
                    # filtering is applied here instead, on the sector's name.
                    raw = self.rss.fetch_news(spec.symbol, company_name=spec.name, count=limit)
                    fetched.providers_tried.append(self.rss.key)
                    fetched.articles.extend(
                        a for a in raw.articles if is_relevant(a.text, tokens)
                    )
                    if raw.unavailable_reason:
                        reasons.append(f"RSS: {raw.unavailable_reason}")
                except Exception as exc:  # noqa: BLE001
                    reasons.append(f"RSS: {type(exc).__name__}: {exc}")

            if not fetched.articles:
                fetched.unavailable_reason = (
                    f"No sector news could be retrieved for {spec.name}. "
                    + " | ".join(reasons)
                    + " Sector news has no dedicated free source; this is a coverage gap."
                )
            market_cache.set(key, fetched, settings.NEWS_CACHE_TTL)

        context = CompanyContext(symbol=spec.symbol, company_name=spec.name, sector=spec.name)
        analyses = [analyse_article(a, context) for a in fetched.articles]
        return group_events(analyses), fetched

    # -- shared with the research service -----------------------------------
    def news_derived_events(self, grouped: DedupeResult) -> List[Dict[str, str]]:
        return events_from_news(grouped.groups)

    def relevance_tokens(self, symbol: str, company_name: Optional[str]) -> List[str]:
        return company_tokens(self.yahoo_symbol(symbol), company_name)
