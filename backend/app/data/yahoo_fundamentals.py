"""Yahoo Finance fundamentals, news and corporate-event provider (Phase 5, step 8).

Together with app.data.yahoo this is the only part of the application that
touches yfinance or pandas. It converts DataFrames and vendor dicts into the
plain objects in app.data.fundamentals_base and nothing else.

Characteristics of this source, surfaced rather than hidden:
  * Yahoo returns AT MOST 4 annual and 5 quarterly periods, whatever range is
    requested. Confirmed in yfinance 1.8 (scrapers/fundamentals.py). Every
    trend and consistency claim downstream is bounded by that.
  * Statement row labels are the vendor's camelCase keys. The lookup below is
    deliberately tolerant so a relabelling upstream degrades one field to
    "missing" instead of silently zeroing a whole statement.
  * Ticker news is locale dependent; Yahoo serves none for some regions. An
    empty list is a real answer and is reported as unavailable, never padded.
  * Promoter holding is not served at all - see UNSUPPORTED_METRICS.
"""

from datetime import date, datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence

from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.data.fundamentals_base import (
    UNSUPPORTED_METRICS,
    CompanyProfile,
    CorporateEvent,
    EventsFetchResult,
    FinancialPeriod,
    FinancialsBundle,
    HoldingSnapshot,
    NewsArticle,
    NewsFetchResult,
    PeriodKind,
    SourceTier,
    StatementSet,
    ValuationInputs,
)

logger = get_logger(__name__)

SOURCE = "Yahoo Finance (delayed, unofficial endpoint)"

#: Yahoo's own hard limit, not a configuration choice.
PERIOD_CAP = {"annual": 4, "quarterly": 5, "trailing": 1}
COVERAGE_NOTE = {
    "annual": "Yahoo serves at most 4 annual periods, so longer-horizon trends cannot be measured.",
    "quarterly": "Yahoo serves at most 5 quarterly periods, so year-on-year quarterly comparison uses the oldest available quarter.",
    "trailing": "Trailing twelve months is a single aggregated period with no history.",
}

#: canonical field -> vendor row keys, most preferred first.
ROW_ALIASES: Dict[str, Sequence[str]] = {
    "revenue": ("TotalRevenue", "OperatingRevenue"),
    "cost_of_revenue": ("CostOfRevenue", "ReconciledCostOfRevenue"),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncome", "TotalOperatingIncomeAsReported"),
    "ebitda": ("EBITDA", "NormalizedEBITDA"),
    "ebit": ("EBIT",),
    "pretax_income": ("PretaxIncome",),
    "net_income": (
        "NetIncome",
        "NetIncomeCommonStockholders",
        "NetIncomeIncludingNoncontrollingInterests",
    ),
    "eps_diluted": ("DilutedEPS", "NormalizedDilutedEPS"),
    "eps_basic": ("BasicEPS", "NormalizedBasicEPS"),
    "interest_expense": ("InterestExpense", "InterestExpenseNonOperating"),
    "tax_provision": ("TaxProvision",),
    "total_assets": ("TotalAssets",),
    "total_liabilities": ("TotalLiabilitiesNetMinorityInterest",),
    "current_liabilities": ("CurrentLiabilities",),
    "current_assets": ("CurrentAssets",),
    "equity": ("StockholdersEquity", "TotalEquityGrossMinorityInterest"),
    "total_debt": ("TotalDebt",),
    "long_term_debt": ("LongTermDebt",),
    "current_debt": ("CurrentDebt",),
    "cash": ("CashAndCashEquivalents", "CashCashEquivalentsAndShortTermInvestments"),
    "invested_capital": ("InvestedCapital",),
    "shares_diluted": ("DilutedAverageShares", "BasicAverageShares"),
    "operating_cash_flow": ("OperatingCashFlow",),
    "free_cash_flow": ("FreeCashFlow",),
    "capex": ("CapitalExpenditure",),
}

#: Which statement each field is expected to come from, so a missing statement
#: reports the fields it owns rather than every field.
FIELD_STATEMENT: Dict[str, str] = {
    **{
        f: "income"
        for f in (
            "revenue", "cost_of_revenue", "gross_profit", "operating_income", "ebitda",
            "ebit", "pretax_income", "net_income", "eps_diluted", "eps_basic",
            "interest_expense", "tax_provision", "shares_diluted",
        )
    },
    **{
        f: "balance"
        for f in (
            "total_assets", "total_liabilities", "current_liabilities", "current_assets",
            "equity", "total_debt", "long_term_debt", "current_debt", "cash",
            "invested_capital",
        )
    },
    **{f: "cashflow" for f in ("operating_cash_flow", "free_cash_flow", "capex")},
}

#: Provider display names mapped to a reliability tier (step 4).
#: Anything unrecognised stays an aggregator - never promoted on a hunch.
OUTLET_TIERS: Dict[str, SourceTier] = {
    "reuters": "established_outlet",
    "bloomberg": "established_outlet",
    "the economic times": "established_outlet",
    "economic times": "established_outlet",
    "business standard": "established_outlet",
    "mint": "established_outlet",
    "livemint": "established_outlet",
    "moneycontrol": "established_outlet",
    "the hindu businessline": "established_outlet",
    "businessline": "established_outlet",
    "financial express": "established_outlet",
    "cnbc": "established_outlet",
    "cnbctv18": "established_outlet",
    "ndtv profit": "established_outlet",
    "bq prime": "established_outlet",
    "the hindu": "established_outlet",
    "times of india": "established_outlet",
    "hindustan times": "established_outlet",
    "forbes": "established_outlet",
    "the wall street journal": "established_outlet",
    "financial times": "established_outlet",
    "associated press": "established_outlet",
    "pti": "established_outlet",
    "press trust of india": "established_outlet",
    "ani": "aggregator",
    "globenewswire": "company_announcement",
    "business wire": "company_announcement",
    "pr newswire": "company_announcement",
    "prnewswire": "company_announcement",
    "accesswire": "company_announcement",
    "newsfile": "company_announcement",
    "yahoo finance": "aggregator",
    "simply wall st": "aggregator",
    "insider monkey": "unverified",
    "zacks": "aggregator",
    "motley fool": "aggregator",
    "benzinga": "aggregator",
    "investing.com": "aggregator",
    "stocktwits": "unverified",
}


def _require_yfinance():
    try:
        import yfinance as yf  # noqa: PLC0415 - lazy so the API boots without it
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise DataUnavailable(
            "The 'yfinance' package is not installed. Run: pip install -r requirements.txt"
        ) from exc
    return yf


def _is_rate_limit(exc: Exception) -> bool:
    return "ratelimit" in type(exc).__name__.lower() or "too many requests" in str(exc).lower()


def _num(value: Any) -> Optional[float]:
    """Coerce a vendor cell to float, or None. NaN and inf are None, not 0."""
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if out != out or out in (float("inf"), float("-inf")):
        return None
    return out


def _norm(label: Any) -> str:
    return "".join(ch for ch in str(label).lower() if ch.isalnum())


def _to_date(value: Any) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    for attr in ("date", "to_pydatetime"):
        fn = getattr(value, attr, None)
        if callable(fn):
            try:
                out = fn()
                return out.date() if isinstance(out, datetime) else out
            except Exception:  # noqa: BLE001
                pass
    try:
        return datetime.fromisoformat(str(value)[:10]).date()
    except Exception:  # noqa: BLE001
        return None


def _to_datetime(value: Any) -> Optional[datetime]:
    """Accept epoch seconds, ISO strings and pandas timestamps alike."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        if value != value:
            return None
        seconds = float(value)
        if seconds > 1e11:  # milliseconds
            seconds /= 1000.0
        try:
            return datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        out = datetime.fromisoformat(text)
        return out if out.tzinfo else out.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    fn = getattr(value, "to_pydatetime", None)
    if callable(fn):
        try:
            out = fn()
            return out if out.tzinfo else out.replace(tzinfo=timezone.utc)
        except Exception:  # noqa: BLE001
            return None
    return None


def classify_source(provider_name: Optional[str]) -> SourceTier:
    """Map an outlet name to a reliability tier. Unknown stays 'aggregator'."""
    if not provider_name:
        return "unverified"
    key = provider_name.strip().lower()
    if key in OUTLET_TIERS:
        return OUTLET_TIERS[key]
    for name, tier in OUTLET_TIERS.items():
        if name in key:
            return tier
    return "aggregator"


class YahooFundamentalsProvider:
    """Fundamentals, news and events from Yahoo.

    ``retries`` applies only to transport-looking failures; a rate limit is
    never retried, because retrying is what caused it.
    """

    key = "yahoo_fundamentals"
    label = "Yahoo Finance fundamentals"

    def __init__(self, retries: int = 1, retry_sleep: float = 0.8) -> None:
        self.retries = max(0, retries)
        self.retry_sleep = retry_sleep
        self._ticker_cache: Dict[str, Any] = {}

    # -- plumbing ------------------------------------------------------------
    def _ticker(self, symbol: str):
        if symbol not in self._ticker_cache:
            yf = _require_yfinance()
            self._ticker_cache[symbol] = yf.Ticker(symbol)
        return self._ticker_cache[symbol]

    def _attempt(self, what: str, fn: Callable[[], Any]) -> Any:
        """Call a vendor accessor with retries, logging and rate-limit respect."""
        import time

        last: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            try:
                return fn()
            except Exception as exc:  # noqa: BLE001
                if _is_rate_limit(exc):
                    raise RateLimited(f"Yahoo Finance rate limit hit fetching {what}") from exc
                last = exc
                if attempt < self.retries:
                    logger.debug("%s failed (%s), retrying", what, type(exc).__name__)
                    time.sleep(self.retry_sleep)
        raise DataUnavailable(f"{what}: {type(last).__name__}: {last}")

    # -- statements ----------------------------------------------------------
    def _frame_rows(self, frame) -> Dict[str, Any]:
        """Index label -> row, keyed by normalised label for tolerant lookup."""
        if frame is None:
            return {}
        try:
            if frame.empty:
                return {}
        except AttributeError:
            return {}
        return {_norm(label): frame.loc[label] for label in frame.index}

    def _columns(self, frames: Sequence[Any]) -> List[Any]:
        """Union of period columns across the three statements, newest first."""
        seen: Dict[Any, Any] = {}
        for frame in frames:
            if frame is None:
                continue
            try:
                if frame.empty:
                    continue
            except AttributeError:
                continue
            for col in frame.columns:
                day = _to_date(col)
                if day is not None and day not in seen:
                    seen[day] = col
        return [seen[d] for d in sorted(seen, reverse=True)]

    def fetch_statements(self, symbol: str, kind: PeriodKind) -> StatementSet:
        ticker = self._ticker(symbol)
        accessors = {
            "annual": ("income_stmt", "balance_sheet", "cash_flow"),
            "quarterly": ("quarterly_income_stmt", "quarterly_balance_sheet", "quarterly_cash_flow"),
            "trailing": ("ttm_income_stmt", None, "ttm_cash_flow"),
        }[kind]

        frames: Dict[str, Any] = {}
        errors: List[str] = []
        for name, attr in zip(("income", "balance", "cashflow"), accessors):
            if attr is None:
                frames[name] = None
                continue
            try:
                frames[name] = self._attempt(f"{symbol} {kind} {name}", lambda a=attr: getattr(ticker, a))
            except RateLimited:
                raise
            except DataUnavailable as exc:
                frames[name] = None
                errors.append(str(exc))

        rows = {name: self._frame_rows(frame) for name, frame in frames.items()}
        if not any(rows.values()):
            return StatementSet(
                symbol=symbol,
                kind=kind,
                source=SOURCE,
                coverage_note=COVERAGE_NOTE[kind],
                unavailable_reason=(
                    "; ".join(errors)
                    if errors
                    else f"The provider returned no {kind} statements for {symbol}."
                ),
            )

        columns = self._columns(list(frames.values()))
        periods: List[FinancialPeriod] = []
        for col in columns[: PERIOD_CAP[kind]]:
            day = _to_date(col)
            if day is None:
                continue
            values: Dict[str, Optional[float]] = {}
            missing: List[str] = []
            for field_name, aliases in ROW_ALIASES.items():
                table = rows.get(FIELD_STATEMENT[field_name]) or {}
                value: Optional[float] = None
                for alias in aliases:
                    row = table.get(_norm(alias))
                    if row is None:
                        continue
                    try:
                        value = _num(row.get(col))
                    except Exception:  # noqa: BLE001
                        value = None
                    if value is not None:
                        break
                if value is None:
                    missing.append(field_name)
                else:
                    values[field_name] = value
            periods.append(
                FinancialPeriod(end_date=day, kind=kind, values=values, missing=missing)
            )

        return StatementSet(
            symbol=symbol,
            kind=kind,
            periods=periods,
            source=SOURCE,
            coverage_note=COVERAGE_NOTE[kind],
            unavailable_reason=None if periods else "No period columns could be read.",
        )

    # -- profile and valuation ----------------------------------------------
    def _info(self, symbol: str) -> Dict[str, Any]:
        ticker = self._ticker(symbol)
        info = self._attempt(f"{symbol} info", lambda: ticker.info)
        return info if isinstance(info, dict) else {}

    def fetch_profile(self, symbol: str, info: Optional[Dict[str, Any]] = None) -> CompanyProfile:
        info = info if info is not None else self._info(symbol)
        wanted = {
            "name": ("longName", "shortName"),
            "exchange": ("fullExchangeName", "exchange"),
            "sector": ("sector",),
            "industry": ("industry",),
            "currency": ("currency",),
            "market_cap": ("marketCap",),
            "shares_outstanding": ("sharesOutstanding", "impliedSharesOutstanding"),
            "website": ("website",),
            "business_summary": ("longBusinessSummary",),
        }
        out: Dict[str, Any] = {}
        missing: List[str] = []
        for target, keys in wanted.items():
            value = next((info.get(k) for k in keys if info.get(k) not in (None, "")), None)
            if target in ("market_cap", "shares_outstanding"):
                value = _num(value)
            if value in (None, ""):
                missing.append(target)
            else:
                out[target] = value
        return CompanyProfile(symbol=symbol, source=SOURCE, missing=missing, **out)

    def fetch_valuation(self, symbol: str, info: Optional[Dict[str, Any]] = None) -> ValuationInputs:
        info = info if info is not None else self._info(symbol)
        mapping = {
            "price": ("currentPrice", "regularMarketPrice", "previousClose"),
            "market_cap": ("marketCap",),
            "enterprise_value": ("enterpriseValue",),
            "trailing_pe": ("trailingPE",),
            "forward_pe": ("forwardPE",),
            "price_to_book": ("priceToBook",),
            "ev_to_ebitda": ("enterpriseToEbitda",),
            "trailing_eps": ("trailingEps",),
            "book_value_per_share": ("bookValue",),
            "reported_peg": ("trailingPegRatio", "pegRatio"),
        }
        out: Dict[str, Optional[float]] = {}
        missing: List[str] = []
        for target, keys in mapping.items():
            value = next((_num(info.get(k)) for k in keys if _num(info.get(k)) is not None), None)
            if value is None:
                missing.append(target)
            else:
                out[target] = value
        return ValuationInputs(symbol=symbol, source=SOURCE, missing=missing, **out)

    def fetch_holdings(self, symbol: str, info: Optional[Dict[str, Any]] = None) -> HoldingSnapshot:
        info = info if info is not None else self._info(symbol)
        insiders = _num(info.get("heldPercentInsiders"))
        institutions = _num(info.get("heldPercentInstitutions"))
        notes = [
            "'Insiders' is Yahoo's US-defined category. It is NOT the Indian promoter "
            "group, and the two figures are not interchangeable.",
        ]
        if insiders is None and institutions is None:
            notes.append("The provider returned no holding percentages for this symbol.")
        return HoldingSnapshot(
            symbol=symbol,
            insiders_pct=round(insiders * 100, 2) if insiders is not None and insiders <= 1 else insiders,
            institutions_pct=(
                round(institutions * 100, 2)
                if institutions is not None and institutions <= 1
                else institutions
            ),
            source=SOURCE,
            notes=notes,
            unsupported=["promoter_holding", "promoter_holding_change"],
        )

    # -- the bundle ----------------------------------------------------------
    def fetch_bundle(self, symbol: str) -> FinancialsBundle:
        """One call per section, each failing independently and reporting why."""
        bundle = FinancialsBundle(symbol=symbol, source=SOURCE)
        info: Dict[str, Any] = {}
        try:
            info = self._info(symbol)
        except RateLimited:
            raise
        except DataUnavailable as exc:
            bundle.errors["info"] = str(exc)

        for section, fn in (
            ("profile", lambda: self.fetch_profile(symbol, info)),
            ("valuation", lambda: self.fetch_valuation(symbol, info)),
            ("holdings", lambda: self.fetch_holdings(symbol, info)),
        ):
            try:
                setattr(bundle, section, fn())
            except RateLimited:
                raise
            except Exception as exc:  # noqa: BLE001
                bundle.errors[section] = f"{type(exc).__name__}: {exc}"

        for kind in ("annual", "quarterly", "trailing"):
            try:
                statements = self.fetch_statements(symbol, kind)  # type: ignore[arg-type]
                setattr(bundle, kind, statements)
                if statements.unavailable_reason:
                    bundle.errors[kind] = statements.unavailable_reason
            except RateLimited:
                raise
            except Exception as exc:  # noqa: BLE001
                bundle.errors[kind] = f"{type(exc).__name__}: {exc}"

        if not bundle.has_any_statements and "info" in bundle.errors:
            raise DataUnavailable(
                f"Nothing could be retrieved for {symbol}: {bundle.errors['info']}"
            )
        return bundle

    # -- news ----------------------------------------------------------------
    def fetch_news(self, symbol: str, count: int = 20) -> NewsFetchResult:
        ticker = self._ticker(symbol)
        result = NewsFetchResult(symbol=symbol, source=SOURCE, providers_tried=[self.key])
        try:
            raw = self._attempt(f"{symbol} news", lambda: ticker.get_news(count=count, tab="all"))
        except RateLimited:
            raise
        except DataUnavailable as exc:
            result.providers_failed[self.key] = str(exc)
            result.unavailable_reason = str(exc)
            return result

        if not raw:
            result.unavailable_reason = (
                f"Yahoo returned no news items for {symbol}. Yahoo's ticker news is "
                f"locale dependent and is often empty for NSE listings; this is the "
                f"provider having nothing, not the company having no news."
            )
            return result

        for item in raw:
            article = self._parse_article(item)
            if article is not None:
                result.articles.append(article)

        if not result.articles:
            result.unavailable_reason = (
                f"{len(raw)} news payloads were returned for {symbol} but none had a "
                f"usable headline."
            )
        return result

    def _parse_article(self, item: Any) -> Optional[NewsArticle]:
        """Handle the yfinance 1.x {'id', 'content': {...}} shape and the older flat one."""
        if not isinstance(item, dict):
            return None
        content = item.get("content") if isinstance(item.get("content"), dict) else item
        title = content.get("title") or content.get("headline")
        if not title or not str(title).strip():
            return None

        provider = content.get("provider")
        provider_name = (
            provider.get("displayName")
            if isinstance(provider, dict)
            else content.get("publisher") or provider
        )

        url: Optional[str] = None
        for key in ("canonicalUrl", "clickThroughUrl", "previewUrl"):
            value = content.get(key)
            if isinstance(value, dict) and value.get("url"):
                url = value["url"]
                break
            if isinstance(value, str) and value:
                url = value
                break
        url = url or content.get("link")

        tickers = [
            t.get("symbol")
            for t in (((content.get("finance") or {}).get("stockTickers")) or [])
            if isinstance(t, dict) and t.get("symbol")
        ]

        return NewsArticle(
            id=str(item.get("id") or content.get("id") or title)[:120],
            title=str(title).strip(),
            url=url,
            provider_name=str(provider_name).strip() if provider_name else None,
            summary=(content.get("summary") or content.get("description") or None),
            published_at=_to_datetime(
                content.get("pubDate")
                or content.get("displayTime")
                or content.get("providerPublishTime")
            ),
            source_tier=classify_source(provider_name if isinstance(provider_name, str) else None),
            content_type=content.get("contentType") or content.get("type"),
            tickers=[t for t in tickers if t],
            source=SOURCE,
        )

    # -- corporate events ----------------------------------------------------
    def fetch_events(self, symbol: str, lookback_days: int = 365) -> EventsFetchResult:
        """Only event kinds Yahoo actually dates. The rest stay declared unsupported."""
        ticker = self._ticker(symbol)
        out = EventsFetchResult(symbol=symbol, source=SOURCE)
        today = datetime.now(timezone.utc).date()

        # Earnings dates (past and scheduled).
        try:
            frame = self._attempt(f"{symbol} earnings dates", lambda: ticker.get_earnings_dates(limit=12))
            if frame is not None and not frame.empty:
                for index in frame.index:
                    day = _to_date(index)
                    if day is None:
                        continue
                    row = frame.loc[index]
                    eps_est = _num(row.get("EPS Estimate")) if hasattr(row, "get") else None
                    reported = _num(row.get("Reported EPS")) if hasattr(row, "get") else None
                    out.events.append(
                        CorporateEvent(
                            symbol=symbol,
                            kind="earnings",
                            event_date=day,
                            title="Earnings date",
                            status="confirmed" if reported is not None else ("estimated" if day >= today else "historical"),
                            detail=(
                                f"Reported EPS {reported}"
                                if reported is not None
                                else (f"Consensus EPS estimate {eps_est}" if eps_est is not None else None)
                            ),
                            source=SOURCE,
                        )
                    )
        except RateLimited:
            raise
        except Exception as exc:  # noqa: BLE001
            out.errors["earnings_dates"] = f"{type(exc).__name__}: {exc}"

        # Calendar: next earnings window plus dividend dates.
        try:
            calendar = self._attempt(f"{symbol} calendar", lambda: ticker.calendar)
            if isinstance(calendar, dict):
                for day in calendar.get("Earnings Date") or []:
                    parsed = _to_date(day)
                    if parsed and not any(
                        e.kind == "earnings" and e.event_date == parsed for e in out.events
                    ):
                        out.events.append(
                            CorporateEvent(
                                symbol=symbol, kind="earnings", event_date=parsed,
                                title="Earnings date (calendar)", status="estimated",
                                detail="Date published by the provider's calendar, subject to change.",
                                source=SOURCE,
                            )
                        )
                for key, kind, title in (
                    ("Dividend Date", "dividend", "Dividend payment date"),
                    ("Ex-Dividend Date", "ex_dividend", "Ex-dividend date"),
                ):
                    parsed = _to_date(calendar.get(key))
                    if parsed:
                        out.events.append(
                            CorporateEvent(
                                symbol=symbol, kind=kind, event_date=parsed, title=title,
                                status="confirmed" if parsed < today else "estimated",
                                source=SOURCE,
                            )
                        )
        except RateLimited:
            raise
        except Exception as exc:  # noqa: BLE001
            out.errors["calendar"] = f"{type(exc).__name__}: {exc}"

        # Realised dividends and splits - genuine history, not a forecast.
        for attr, kind, title in (
            ("dividends", "dividend", "Dividend"),
            ("splits", "split", "Stock split"),
        ):
            try:
                series = self._attempt(f"{symbol} {attr}", lambda a=attr: getattr(ticker, a))
                if series is None or len(series) == 0:
                    continue
                for index in list(series.index)[-12:]:
                    day = _to_date(index)
                    if day is None or (today - day).days > lookback_days:
                        continue
                    amount = _num(series.loc[index])
                    out.events.append(
                        CorporateEvent(
                            symbol=symbol, kind=kind, event_date=day, title=title,
                            status="historical", amount=amount,
                            detail=(
                                f"{amount} per share" if kind == "dividend" and amount is not None
                                else (f"Ratio {amount}" if amount is not None else None)
                            ),
                            source=SOURCE,
                        )
                    )
            except RateLimited:
                raise
            except Exception as exc:  # noqa: BLE001
                out.errors[attr] = f"{type(exc).__name__}: {exc}"

        out.events.sort(key=lambda e: (e.event_date or date.min), reverse=True)
        return out

    # -- health --------------------------------------------------------------
    def unsupported_metrics(self) -> Dict[str, str]:
        return dict(UNSUPPORTED_METRICS)
