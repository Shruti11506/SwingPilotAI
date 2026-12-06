"""Optional RSS news provider (Phase 5, step 4).

Why this exists and why it ships switched off
---------------------------------------------
Yahoo's ticker news is locale dependent and frequently empty for NSE listings,
so a second source is genuinely useful. But two project rules apply:

  * do not scrape websites in ways that violate their terms, and
  * do not introduce a paid subscription without approval.

An RSS feed is published by its owner precisely to be read by software, which
makes it the one honest free option. Even so, which feeds are acceptable is the
operator's decision, not the application's, so **no feed URLs are shipped**. The
provider is inert until ``NEWS_RSS_FEEDS`` lists feeds in the environment, and
it never guesses a feed URL.

Parsing is standard-library ``xml.etree`` plus ``email.utils`` for RFC-822
dates - no new dependency. Transport is httpx with an explicit timeout.
"""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional, Sequence
from xml.etree import ElementTree

from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.data.fundamentals_base import NewsArticle, NewsFetchResult
from app.data.yahoo_fundamentals import classify_source
from app.news.relevance import company_tokens, is_relevant

logger = get_logger(__name__)

SOURCE = "Configured RSS feeds"

_ATOM = "{http://www.w3.org/2005/Atom}"


def _text(node, *paths: str) -> Optional[str]:
    for path in paths:
        found = node.find(path)
        if found is not None and (found.text or "").strip():
            return (found.text or "").strip()
    return None


def _parse_datetime(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    raw = raw.strip()
    try:
        out = parsedate_to_datetime(raw)
        return out if out.tzinfo else out.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError, IndexError):
        pass
    text = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        out = datetime.fromisoformat(text)
        return out if out.tzinfo else out.replace(tzinfo=timezone.utc)
    except ValueError:
        return None



class RssNewsProvider:
    """Reads configured feeds and keeps only articles naming the company."""

    key = "rss_news"
    label = "Configured RSS feeds"

    def __init__(
        self,
        feeds: Optional[Sequence[str]] = None,
        timeout: float = 8.0,
        max_items_per_feed: int = 40,
    ) -> None:
        self.feeds = [f.strip() for f in (feeds or []) if f.strip()]
        self.timeout = timeout
        self.max_items_per_feed = max_items_per_feed

    @property
    def configured(self) -> bool:
        return bool(self.feeds)

    def _get(self, url: str) -> str:
        try:
            import httpx  # noqa: PLC0415 - lazy, matches the rest of the provider layer
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise DataUnavailable("The 'httpx' package is not installed.") from exc

        try:
            response = httpx.get(
                url,
                timeout=self.timeout,
                follow_redirects=True,
                headers={"User-Agent": "SwingPilotAI/0.1 (research tool; contact: operator)"},
            )
        except Exception as exc:  # noqa: BLE001
            raise DataUnavailable(f"{url}: {type(exc).__name__}: {exc}") from exc

        if response.status_code == 429:
            raise RateLimited(f"{url} returned 429 Too Many Requests")
        if response.status_code >= 400:
            raise DataUnavailable(f"{url} returned HTTP {response.status_code}")
        return response.text

    def _parse(self, xml_text: str, feed_url: str) -> List[NewsArticle]:
        try:
            root = ElementTree.fromstring(xml_text)
        except ElementTree.ParseError as exc:
            raise DataUnavailable(f"{feed_url}: not valid XML ({exc})") from exc

        host = feed_url.split("/")[2] if "//" in feed_url else feed_url
        channel_title = _text(root, "./channel/title", f"./{_ATOM}title") or host

        nodes = root.findall("./channel/item") or root.findall(f"./{_ATOM}entry")
        out: List[NewsArticle] = []
        for node in nodes[: self.max_items_per_feed]:
            title = _text(node, "title", f"{_ATOM}title")
            if not title:
                continue

            link = _text(node, "link", "guid")
            if not link:
                atom_link = node.find(f"{_ATOM}link")
                if atom_link is not None:
                    link = atom_link.get("href")

            summary = _text(node, "description", f"{_ATOM}summary", f"{_ATOM}content")
            published = _parse_datetime(
                _text(node, "pubDate", f"{_ATOM}published", f"{_ATOM}updated")
            )
            source_name = _text(node, "source") or channel_title

            out.append(
                NewsArticle(
                    id=(link or title)[:120],
                    title=title,
                    url=link,
                    provider_name=source_name,
                    summary=summary,
                    published_at=published,
                    source_tier=classify_source(source_name),
                    content_type="STORY",
                    source=f"{SOURCE}: {feed_url}",
                )
            )
        return out

    def fetch_news(
        self, symbol: str, company_name: Optional[str] = None, count: int = 20
    ) -> NewsFetchResult:
        result = NewsFetchResult(symbol=symbol, source=SOURCE, providers_tried=[self.key])
        if not self.configured:
            result.unavailable_reason = (
                "No RSS feeds are configured. Set NEWS_RSS_FEEDS to a comma-separated "
                "list of feed URLs you have confirmed you may consume. SwingPilot ships "
                "no feed URLs on purpose."
            )
            return result

        tokens = company_tokens(symbol, company_name)
        if not tokens:
            result.unavailable_reason = (
                f"No distinctive name tokens for {symbol}, so market-wide feeds cannot be "
                f"filtered down to this company without guessing."
            )
            return result

        seen: Dict[str, None] = {}
        for feed in self.feeds:
            try:
                for article in self._parse(self._get(feed), feed):
                    if not is_relevant(article.text, tokens):
                        continue
                    if article.id in seen:
                        continue
                    seen[article.id] = None
                    result.articles.append(article)
            except RateLimited as exc:
                result.providers_failed[feed] = str(exc)
            except DataUnavailable as exc:
                result.providers_failed[feed] = str(exc)
            except Exception as exc:  # noqa: BLE001 - one bad feed must not sink the rest
                result.providers_failed[feed] = f"{type(exc).__name__}: {exc}"

        result.articles.sort(
            key=lambda a: a.published_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True
        )
        result.articles = result.articles[:count]

        if not result.articles:
            if result.providers_failed and len(result.providers_failed) == len(self.feeds):
                result.unavailable_reason = (
                    f"Every configured feed failed: "
                    f"{'; '.join(f'{k} -> {v}' for k, v in result.providers_failed.items())}"
                )
            else:
                result.unavailable_reason = (
                    f"{len(self.feeds)} feed(s) were read but none carried an article naming "
                    f"{company_name or symbol}."
                )
        return result
