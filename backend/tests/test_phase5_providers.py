"""Phase 5 step 8: provider failure, rate limits, fallbacks, caching and health.

These are the paths where fake data creeps in, so each one is pinned: a failed
provider produces an explicit unavailable status with the reason, a second
provider is tried without hiding the first one's failure, the cache is scoped by
provider, and a source that cannot be used is listed rather than omitted.
"""

from datetime import datetime, timedelta, timezone

from app.data.base import DataUnavailable, RateLimited
from app.data.cache import TTLCache, market_cache
from app.data.fundamentals_base import (
    TIER_RANK,
    UNSUPPORTED_EVENTS,
    UNSUPPORTED_METRICS,
    Freshness,
    NewsFetchResult,
)
from app.data.providers import DECLARED_UNAVAILABLE, ProviderRegistry, provider_registry
from app.data.rss_news import RssNewsProvider
from app.services.news_service import NewsService
from tests.fixtures import financials as F

RSS_XML = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <title>Example Business Wire</title>
  <item>
    <title>TestCo Industries bags Rs 1,200 crore order from NHAI</title>
    <link>https://example.invalid/rss/1</link>
    <description>The company said the contract will be executed over three years.</description>
    <pubDate>Mon, 24 Nov 2026 09:30:00 +0530</pubDate>
  </item>
  <item>
    <title>Unrelated Corp announces a buyback</title>
    <link>https://example.invalid/rss/2</link>
    <pubDate>Mon, 24 Nov 2026 10:00:00 +0530</pubDate>
  </item>
</channel></rss>"""


class FakeYahooNews:
    """Stands in for the vendor provider. No network, no pandas."""

    key = "fake_yahoo"

    def __init__(self, articles=None, raises=None, reason=None):
        self._articles = articles or []
        self._raises = raises
        self._reason = reason
        self.calls = 0

    def fetch_news(self, symbol, count=20):
        self.calls += 1
        if self._raises is not None:
            raise self._raises
        return NewsFetchResult(
            symbol=symbol,
            articles=list(self._articles),
            source="fake",
            providers_tried=[self.key],
            unavailable_reason=self._reason,
        )


def service(provider, feeds=None):
    market_cache.clear()
    provider_registry.reset()
    return NewsService(provider=provider, rss=RssNewsProvider(feeds=feeds or []))


# --------------------------------------------------------------------------- #
# The TTL cache
# --------------------------------------------------------------------------- #
def test_the_cache_returns_a_value_then_forgets_it_when_invalidated():
    cache = TTLCache()
    cache.set("k", "v", 60)
    assert cache.get("k") == "v"
    assert cache.invalidate("k") is True
    assert cache.get("k") is None


def test_an_expired_entry_is_a_miss_not_a_stale_hit():
    cache = TTLCache()
    cache.set("k", "v", 0)
    assert cache.get("k") is None


def test_get_or_set_computes_once():
    cache = TTLCache()
    calls = []

    def factory():
        calls.append(1)
        return "value"

    assert cache.get_or_set("k", 60, factory) == "value"
    assert cache.get_or_set("k", 60, factory) == "value"
    assert len(calls) == 1


def test_a_prefix_can_be_invalidated_for_one_symbol():
    cache = TTLCache()
    cache.set("news:yahoo:TESTCO:a", 1, 60)
    cache.set("news:yahoo:TESTCO:b", 2, 60)
    cache.set("news:yahoo:OTHER:a", 3, 60)
    assert cache.invalidate_prefix("news:yahoo:TESTCO") == 2
    assert cache.get("news:yahoo:OTHER:a") == 3


def test_cache_keys_are_scoped_by_provider():
    # The Phase 2 lesson: a key without the provider in it lets one provider
    # serve data another provider fetched.
    first = service(FakeYahooNews(articles=[F.article("TestCo bags an order")]))
    first.get_company_news("TESTCO")
    starved = FakeYahooNews(reason="returned no articles")
    starved.key = "other_provider"
    second = NewsService(provider=starved, rss=RssNewsProvider(feeds=[]))
    result = second.get_company_news("TESTCO")
    assert result.articles == [], "a different provider must not inherit the first one's cache"
    assert starved.calls == 1


# --------------------------------------------------------------------------- #
# Provider failure and rate limits
# --------------------------------------------------------------------------- #
def test_a_provider_failure_becomes_an_explicit_unavailable_reason():
    news = service(FakeYahooNews(raises=DataUnavailable("HTTP 503 from the vendor")))
    result = news.get_company_news("TESTCO")
    assert result.articles == []
    assert result.unavailable_reason
    assert "503" in result.unavailable_reason
    assert "nothing was retrieved" in result.unavailable_reason


def test_a_rate_limit_is_recorded_as_a_rate_limit_not_a_generic_error():
    news = service(FakeYahooNews(raises=RateLimited("Yahoo rate limit hit")))
    news.get_company_news("TESTCO")
    health = provider_registry.get("fake_yahoo_news")
    assert health is not None
    assert health.rate_limited == 1
    assert health.failures == 1


def test_an_empty_provider_response_is_not_reported_as_a_quiet_week():
    news = service(FakeYahooNews(reason="Yahoo serves no ticker news for this locale"))
    result = news.get_company_news("TESTCO")
    assert result.unavailable_reason
    assert "locale" in result.unavailable_reason


def test_a_failure_in_one_provider_does_not_hide_the_other():
    news = service(
        FakeYahooNews(raises=DataUnavailable("vendor down")),
        feeds=["https://example.invalid/feed.xml"],
    )
    news.rss._get = lambda url: RSS_XML  # type: ignore[assignment]
    result = news.get_company_news("TESTCO", company_name="TestCo Industries")
    assert result.articles, "the fallback provider should still have delivered"
    assert any("vendor down" in reason for reason in result.providers_failed.values())


def test_both_providers_are_named_as_tried():
    news = service(
        FakeYahooNews(articles=[F.article("TestCo bags an order")]),
        feeds=["https://example.invalid/feed.xml"],
    )
    news.rss._get = lambda url: RSS_XML  # type: ignore[assignment]
    result = news.get_company_news("TESTCO", company_name="TestCo Industries")
    assert len(result.providers_tried) >= 2


def test_an_unconfigured_fallback_is_reported_rather_than_silently_skipped():
    news = service(FakeYahooNews(reason="no articles"))
    result = news.get_company_news("TESTCO")
    assert any("not configured" in tried for tried in result.providers_tried)
    assert "NEWS_RSS_FEEDS" in result.unavailable_reason


def test_the_same_story_from_two_providers_is_merged_by_identity():
    shared = F.article("TestCo bags Rs 1,200 crore order", url="https://example.invalid/rss/1")
    news = service(FakeYahooNews(articles=[shared]), feeds=["https://example.invalid/feed.xml"])
    news.rss._get = lambda url: RSS_XML  # type: ignore[assignment]
    result = news.get_company_news("TESTCO", company_name="TestCo Industries")
    urls = [a.url for a in result.articles]
    assert len(urls) == len(set(urls)), "one URL fetched twice is one article"


# --------------------------------------------------------------------------- #
# The RSS provider ships inert
# --------------------------------------------------------------------------- #
def test_no_feed_urls_are_shipped_with_the_project():
    assert RssNewsProvider().configured is False
    result = RssNewsProvider().fetch_news("TESTCO.NS")
    assert result.articles == []
    assert "no feed urls" in result.unavailable_reason.lower() or "NEWS_RSS_FEEDS" in result.unavailable_reason


def test_a_configured_feed_keeps_only_articles_naming_the_company():
    provider = RssNewsProvider(feeds=["https://example.invalid/feed.xml"])
    provider._get = lambda url: RSS_XML  # type: ignore[assignment]
    result = provider.fetch_news("TESTCO.NS", company_name="TestCo Industries")
    titles = [a.title for a in result.articles]
    assert any("TestCo" in t for t in titles)
    assert not any("Unrelated Corp" in t for t in titles)


def test_a_feed_article_keeps_its_source_tier_and_timestamp():
    provider = RssNewsProvider(feeds=["https://example.invalid/feed.xml"])
    provider._get = lambda url: RSS_XML  # type: ignore[assignment]
    article = provider.fetch_news("TESTCO.NS", company_name="TestCo Industries").articles[0]
    assert article.source_tier in TIER_RANK
    assert article.published_at is not None
    assert article.url
    assert article.provider_name


def test_malformed_xml_is_reported_against_that_feed_only():
    provider = RssNewsProvider(feeds=["https://example.invalid/bad.xml", "https://example.invalid/feed.xml"])

    def fake_get(url):
        return "<not xml" if "bad" in url else RSS_XML

    provider._get = fake_get  # type: ignore[assignment]
    result = provider.fetch_news("TESTCO.NS", company_name="TestCo Industries")
    assert result.articles, "the healthy feed must still be used"
    assert any("bad.xml" in key for key in result.providers_failed)


def test_every_feed_failing_is_stated_as_such():
    provider = RssNewsProvider(feeds=["https://example.invalid/a.xml"])

    def fake_get(url):
        raise DataUnavailable(f"{url} returned HTTP 500")

    provider._get = fake_get  # type: ignore[assignment]
    result = provider.fetch_news("TESTCO.NS", company_name="TestCo Industries")
    assert result.articles == []
    assert "Every configured feed failed" in result.unavailable_reason


# --------------------------------------------------------------------------- #
# Health and declared gaps
# --------------------------------------------------------------------------- #
def test_registry_tracks_calls_successes_and_failures():
    registry = ProviderRegistry()
    registry.register(key="p", label="P", kind="news", enabled=True, configured=True)
    assert registry.get("p").status == "idle"
    registry.record_success("p")
    assert registry.get("p").status == "ok"
    registry.record_failure("p", "boom")
    health = registry.get("p")
    assert health.status == "degraded", "one failure after a success is degraded, not dead"
    assert health.calls == 2 and health.failures == 1
    assert health.last_error == "boom"


def test_a_provider_that_has_only_ever_failed_is_reported_as_failing():
    registry = ProviderRegistry()
    registry.register(key="p", label="P", kind="news", enabled=True, configured=True)
    registry.record_failure("p", "boom")
    assert registry.get("p").status == "failing"


def test_an_unconfigured_provider_is_reported_as_not_configured():
    registry = ProviderRegistry()
    registry.register(key="p", label="P", kind="news", enabled=True, configured=False)
    assert registry.get("p").status == "not_configured"


def test_a_source_that_cannot_be_used_is_listed_with_its_reason():
    registry = ProviderRegistry()
    listed = {health.key: health for health in registry.all()}
    for key in DECLARED_UNAVAILABLE:
        assert key in listed, "hiding an unavailable source makes it look like there is no news"
        assert listed[key].note
        assert listed[key].configured is False


def test_the_unsupported_metric_and_event_lists_explain_themselves():
    for note in UNSUPPORTED_METRICS.values():
        assert len(note) > 40
    for note in UNSUPPORTED_EVENTS.values():
        assert len(note) > 20


def test_promoter_holding_is_declared_unsupported_rather_than_substituted():
    note = UNSUPPORTED_METRICS["promoter_holding"]
    assert "insiders" in note, "the provider's insiders % is a different category"


# --------------------------------------------------------------------------- #
# Freshness
# --------------------------------------------------------------------------- #
def test_freshness_reports_age_in_words():
    now = Freshness(retrieved_at=datetime.now(timezone.utc))
    assert "just now" in now.label
    old = Freshness(retrieved_at=datetime.now(timezone.utc) - timedelta(hours=5))
    assert "h ago" in old.label
    ancient = Freshness(retrieved_at=datetime.now(timezone.utc) - timedelta(days=3))
    assert "d ago" in ancient.label


def test_freshness_carries_the_reporting_period_for_statements():
    freshness = F.growing_company().freshness
    assert freshness.reporting_period == "FY2025"
