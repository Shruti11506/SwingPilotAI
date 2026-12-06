"""Deterministic fixtures for the Phase 5 fundamental, news and event engines.

Synthetic statements and headlines with known shapes. Nothing here is real
company data, and nothing here is ever served by the application - it exists
only so the arithmetic and the classification rules can be pinned down.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence

from app.data.fundamentals_base import (
    CorporateEvent,
    FinancialPeriod,
    NewsArticle,
    StatementSet,
    ValuationInputs,
)

#: Indian fiscal years end on 31 March, which is what FinancialPeriod.label assumes.
FY_ENDS = (date(2025, 3, 31), date(2024, 3, 31), date(2023, 3, 31), date(2022, 3, 31))


def period(
    end: date,
    kind: str = "annual",
    **values: Optional[float],
) -> FinancialPeriod:
    """One period. Only the fields passed in exist; the rest are genuinely absent."""
    present = {k: v for k, v in values.items() if v is not None}
    return FinancialPeriod(end_date=end, kind=kind, values=present, missing=[])


def statements(
    periods: Sequence[FinancialPeriod],
    symbol: str = "TESTCO",
    kind: str = "annual",
    source: str = "test fixture",
    coverage_note: Optional[str] = None,
) -> StatementSet:
    """Newest first, which is the order every engine assumes."""
    return StatementSet(
        symbol=symbol,
        kind=kind,
        periods=list(periods),
        source=source,
        retrieved_at=datetime.now(timezone.utc),
        coverage_note=coverage_note,
    )


def growing_company(symbol: str = "GROWCO") -> StatementSet:
    """Four years of rising revenue, profit, margins and clean cash conversion."""
    rows = [
        # newest first
        dict(revenue=1000.0, operating_income=200.0, net_income=140.0, ebitda=240.0,
             ebit=200.0, eps_diluted=14.0, interest_expense=10.0,
             total_assets=1200.0, current_liabilities=200.0, equity=700.0,
             total_debt=200.0, cash=150.0, operating_cash_flow=160.0,
             free_cash_flow=110.0, capex=50.0),
        dict(revenue=870.0, operating_income=165.0, net_income=112.0, ebitda=200.0,
             ebit=165.0, eps_diluted=11.2, interest_expense=10.0,
             total_assets=1080.0, current_liabilities=190.0, equity=600.0,
             total_debt=200.0, cash=120.0, operating_cash_flow=128.0,
             free_cash_flow=85.0, capex=43.0),
        dict(revenue=760.0, operating_income=133.0, net_income=88.0, ebitda=165.0,
             ebit=133.0, eps_diluted=8.8, interest_expense=11.0,
             total_assets=980.0, current_liabilities=180.0, equity=520.0,
             total_debt=210.0, cash=95.0, operating_cash_flow=101.0,
             free_cash_flow=66.0, capex=35.0),
        dict(revenue=660.0, operating_income=105.0, net_income=66.0, ebitda=132.0,
             ebit=105.0, eps_diluted=6.6, interest_expense=12.0,
             total_assets=890.0, current_liabilities=175.0, equity=450.0,
             total_debt=220.0, cash=80.0, operating_cash_flow=76.0,
             free_cash_flow=48.0, capex=28.0),
    ]
    return statements([period(FY_ENDS[i], **row) for i, row in enumerate(rows)], symbol=symbol)


def deteriorating_company(symbol: str = "FADECO") -> StatementSet:
    """Falling revenue and profit, shrinking margins, rising debt, weak cash."""
    rows = [
        dict(revenue=700.0, operating_income=35.0, net_income=10.0, ebitda=60.0,
             ebit=35.0, eps_diluted=1.0, interest_expense=45.0,
             total_assets=1500.0, current_liabilities=400.0, equity=300.0,
             total_debt=900.0, cash=40.0, operating_cash_flow=-20.0,
             free_cash_flow=-90.0, capex=70.0),
        dict(revenue=820.0, operating_income=70.0, net_income=38.0, ebitda=100.0,
             ebit=70.0, eps_diluted=3.8, interest_expense=38.0,
             total_assets=1450.0, current_liabilities=380.0, equity=330.0,
             total_debt=760.0, cash=60.0, operating_cash_flow=25.0,
             free_cash_flow=-30.0, capex=55.0),
        dict(revenue=900.0, operating_income=108.0, net_income=66.0, ebitda=140.0,
             ebit=108.0, eps_diluted=6.6, interest_expense=30.0,
             total_assets=1380.0, current_liabilities=350.0, equity=360.0,
             total_debt=640.0, cash=90.0, operating_cash_flow=72.0,
             free_cash_flow=20.0, capex=52.0),
        dict(revenue=950.0, operating_income=142.0, net_income=95.0, ebitda=180.0,
             ebit=142.0, eps_diluted=9.5, interest_expense=24.0,
             total_assets=1300.0, current_liabilities=330.0, equity=400.0,
             total_debt=520.0, cash=130.0, operating_cash_flow=105.0,
             free_cash_flow=55.0, capex=50.0),
    ]
    return statements([period(FY_ENDS[i], **row) for i, row in enumerate(rows)], symbol=symbol)


def single_period(symbol: str = "THINCO", **values: Optional[float]) -> StatementSet:
    """One period only - every multi-period claim must refuse on this."""
    base = dict(revenue=500.0, net_income=50.0, equity=300.0)
    base.update({k: v for k, v in values.items() if v is not None})
    return statements([period(FY_ENDS[0], **base)], symbol=symbol)


def empty_statements(symbol: str = "NODATA", reason: str = "provider returned no statements") -> StatementSet:
    return StatementSet(symbol=symbol, kind="annual", periods=[], unavailable_reason=reason)


def quarterly_company(symbol: str = "QCO") -> StatementSet:
    """Five quarters, so a year-on-year quarterly comparison is possible."""
    ends = [date(2025, 9, 30), date(2025, 6, 30), date(2025, 3, 31),
            date(2024, 12, 31), date(2024, 9, 30)]
    revenues = [300.0, 280.0, 265.0, 250.0, 240.0]
    profits = [40.0, 36.0, 34.0, 30.0, 28.0]
    return statements(
        [
            period(end, kind="quarterly", revenue=rev, net_income=profit,
                   operating_income=profit * 1.4, equity=600.0, revenue_dummy=None)
            for end, rev, profit in zip(ends, revenues, profits)
        ],
        symbol=symbol,
        kind="quarterly",
    )


def valuation_inputs(**overrides) -> ValuationInputs:
    base = dict(
        symbol="TESTCO", price=700.0, market_cap=70_000_000_000.0,
        enterprise_value=72_000_000_000.0, trailing_pe=25.0, price_to_book=4.0,
        ev_to_ebitda=14.0, trailing_eps=28.0, book_value_per_share=175.0,
        source="test fixture",
    )
    base.update(overrides)
    return ValuationInputs(**base)


def article(
    title: str,
    hours_ago: float = 4.0,
    tier: str = "established_outlet",
    provider: str = "Test Wire",
    summary: Optional[str] = None,
    article_id: Optional[str] = None,
    url: Optional[str] = None,
) -> NewsArticle:
    # Identity has to be unique per (headline, outlet, time): two fixtures sharing
    # one URL are duplicates by definition, which would mask the real rules.
    slug = abs(hash((title, provider, round(hours_ago, 3)))) % 10**8
    return NewsArticle(
        id=article_id or f"a-{slug}",
        title=title,
        url=url if url is not None else f"https://example.invalid/story/{slug}",
        provider_name=provider,
        summary=summary,
        published_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        source_tier=tier,  # type: ignore[arg-type]
        tickers=["TESTCO.NS"],
        source="test fixture",
    )


def event(
    kind: str = "earnings",
    days_away: Optional[int] = 5,
    title: str = "Quarterly results",
    status: str = "confirmed",
    amount: Optional[float] = None,
) -> CorporateEvent:
    when = None if days_away is None else date.today() + timedelta(days=days_away)
    return CorporateEvent(
        symbol="TESTCO",
        kind=kind,  # type: ignore[arg-type]
        event_date=when,
        title=title,
        status=status,  # type: ignore[arg-type]
        amount=amount,
        source="test fixture",
    )


def price_history(closes: Sequence[float], end: Optional[date] = None) -> List[tuple]:
    """[(day, close)] oldest first, one calendar day apart."""
    last = end or date.today()
    return [(last - timedelta(days=len(closes) - 1 - i), c) for i, c in enumerate(closes)]
