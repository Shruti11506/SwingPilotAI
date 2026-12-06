"""Phase 5 steps 6 and 7: the combined view and the research report.

Two properties matter most. The combined view must find the places where the
three views contradict each other instead of averaging them away, and neither
it nor the report may produce a BUY/SELL verdict - that is Phase 6, and issuing
one here would be a recommendation with no risk machinery behind it.
"""

from app.fundamentals.metrics import growth_metrics, period_metrics
from app.fundamentals.quality import assess_quality
from app.fundamentals.redflags import detect_red_flags
from app.fundamentals.trends import analyse_trends
from app.fundamentals.valuation import assess_valuation
from app.news.analyze import CompanyContext, analyse_articles
from app.news.dedupe import group_events
from app.news.events import build_event_intelligence
from app.research.combined import (
    FundamentalView,
    NewsView,
    TechnicalView,
    build_combined,
    find_alignments,
    fundamental_view,
    news_view,
    technical_view,
)
from app.research.report import build_research_report
from app.data.fundamentals_base import CompanyProfile, EventsFetchResult
from tests.fixtures import financials as F

CONTEXT = CompanyContext(
    symbol="TESTCO", company_name="TestCo Industries",
    market_cap=70_000_000_000.0, annual_revenue=10_000_000_000.0,
)

FORBIDDEN = ("buy ", "sell ", "strong buy", "target price", "we recommend", "accumulate")


def fundamental_for(statements):
    trends = analyse_trends(statements)
    quality = assess_quality(statements.symbol, statements, trends)
    flags = detect_red_flags(statements.symbol, statements, trends)
    valuation = assess_valuation(statements.symbol, F.valuation_inputs(), statements)
    return (
        fundamental_view(
            quality,
            metrics=period_metrics(statements.latest),
            growth=growth_metrics(statements),
            valuation=valuation,
            red_flags=flags,
        ),
        trends,
        quality,
        flags,
        valuation,
    )


def news_for(headlines):
    grouped = group_events(analyse_articles([F.article(h, hours_ago=5) for h in headlines], CONTEXT))
    events = build_event_intelligence(
        EventsFetchResult(symbol="TESTCO", events=[F.event("earnings", 4)], source="test fixture")
    )
    return news_view(grouped, events, article_count=len(headlines)), grouped, events


def bullish_technical() -> TechnicalView:
    return TechnicalView(
        status="ok", trend="bullish", momentum="strong", volume="confirming",
        structure="higher highs", volatility="normal", support=[600.0], resistance=[720.0],
        score=78.0, score_band="strong", setup_conclusion="Pullback setup valid",
        valid_setups=["pullback"], entry_context=["above 660"], invalidation=["below 600"],
        as_of="2026-11-27",
    )


# --------------------------------------------------------------------------- #
# The three views
# --------------------------------------------------------------------------- #
def test_the_fundamental_view_carries_the_headline_figures():
    view, *_ = fundamental_for(F.growing_company())
    assert view.quality_score is not None
    assert view.revenue_growth is not None
    assert view.net_margin is not None
    assert view.roce is not None
    assert view.unavailable_reason is None


def test_a_missing_figure_in_the_view_is_none_not_zero():
    view, *_ = fundamental_for(F.single_period())
    assert view.revenue_growth is None, "one period cannot produce growth"
    assert view.missing or view.quality_score is None


def test_the_news_view_splits_catalysts_from_risks():
    view, _, _ = news_for(
        [
            "TestCo bags Rs 1,200 crore order from NHAI",
            "SEBI issues show-cause notice to TestCo over disclosure lapses",
        ]
    )
    assert view.positive_catalysts
    assert view.negative_catalysts
    assert view.event_count == 2


def test_the_news_view_reports_the_upcoming_event_window():
    view, _, _ = news_for(["TestCo bags Rs 1,200 crore order from NHAI"])
    assert view.event_risk_within_days == 4
    assert view.upcoming_events


def test_an_unavailable_technical_view_states_its_reason():
    view = technical_view(None, unavailable_reason="no price history for this symbol")
    assert view.score is None
    assert view.unavailable_reason == "no price history for this symbol"


# --------------------------------------------------------------------------- #
# Alignment - agreement and, more importantly, conflict
# --------------------------------------------------------------------------- #
def test_strong_technicals_against_weak_fundamentals_are_reported_as_a_conflict():
    weak, *_ = fundamental_for(F.deteriorating_company())
    view, _, _ = news_for(["TestCo bags Rs 1,200 crore order from NHAI"])
    alignments = find_alignments(bullish_technical(), weak, view)
    assert any(a.kind == "conflict" for a in alignments), (
        "a bullish chart on a deteriorating balance sheet is the conflict this view exists for"
    )


def test_strong_technicals_with_strong_fundamentals_are_reported_as_agreement():
    strong, *_ = fundamental_for(F.growing_company())
    view, _, _ = news_for(["TestCo bags Rs 1,200 crore order from NHAI"])
    alignments = find_alignments(bullish_technical(), strong, view)
    assert any(a.kind == "agreement" for a in alignments)


def test_a_setup_running_into_results_is_raised_as_a_caution():
    strong, *_ = fundamental_for(F.growing_company())
    view, _, _ = news_for(["TestCo bags Rs 1,200 crore order from NHAI"])
    alignments = find_alignments(bullish_technical(), strong, view)
    assert any("event" in a.headline.lower() or "result" in a.detail.lower() for a in alignments)


def test_every_alignment_names_the_views_it_came_from():
    strong, *_ = fundamental_for(F.growing_company())
    view, _, _ = news_for(["TestCo bags Rs 1,200 crore order from NHAI"])
    for alignment in find_alignments(bullish_technical(), strong, view):
        assert alignment.views, f"{alignment.key} does not say which views it compared"
        assert alignment.detail
        assert alignment.kind in {"agreement", "conflict", "caution"}


# --------------------------------------------------------------------------- #
# The combined object
# --------------------------------------------------------------------------- #
def test_the_combined_view_collects_every_data_gap():
    sparse, *_ = fundamental_for(F.single_period())
    combined = build_combined(
        "TESTCO", "TestCo Industries",
        technical_view(None, unavailable_reason="no price history"),
        sparse,
        NewsView(unavailable_reason="no news provider returned anything"),
    )
    assert combined.data_gaps
    joined = " ".join(combined.data_gaps)
    assert "technical" in joined and "news" in joined


def test_the_combined_view_issues_no_buy_or_sell_verdict():
    strong, *_ = fundamental_for(F.growing_company())
    view, _, _ = news_for(["TestCo bags Rs 1,200 crore order from NHAI"])
    combined = build_combined("TESTCO", "TestCo Industries", bullish_technical(), strong, view)
    # The notice is allowed to name the verdicts it withholds; the analysis is not.
    analysis = " ".join(a.headline + " " + a.detail for a in combined.alignments).lower()
    for phrase in FORBIDDEN:
        assert phrase not in analysis, f"combined intelligence must not say '{phrase.strip()}'"
    notice = combined.notice.lower()
    assert "not a trade decision" in notice
    assert "verdict is produced" in notice


def test_the_combined_notice_says_it_is_not_a_decision():
    combined = build_combined(
        "TESTCO", None, bullish_technical(), FundamentalView(), NewsView()
    )
    assert combined.notice


# --------------------------------------------------------------------------- #
# The research report
# --------------------------------------------------------------------------- #
def build_report(statements, headlines):
    view, trends, quality, flags, valuation = fundamental_for(statements)
    news, grouped, events = news_for(headlines)
    combined = build_combined(statements.symbol, "TestCo Industries", bullish_technical(), view, news)
    profile = CompanyProfile(
        symbol=statements.symbol, name="TestCo Industries", exchange="NSE",
        sector="Industrials", industry="Infrastructure", currency="INR",
        market_cap=70_000_000_000.0, source="test fixture",
    )
    return build_research_report(
        symbol=statements.symbol, profile=profile, trends=trends, quality=quality,
        red_flags=flags, valuation=valuation, combined=combined, news=grouped,
        news_unavailable=None, events=events, statement_coverage=statements.coverage_note,
        provider_errors={}, freshness={"statements": statements.freshness},
    )


def test_the_report_fills_every_section_the_brief_lists():
    report = build_report(F.growing_company(), ["TestCo bags Rs 1,200 crore order from NHAI"])
    assert report.company.name == "TestCo Industries"
    assert report.company.sector == "Industrials"
    assert report.fundamental_summary
    assert report.technical_summary
    assert report.news_summary
    assert report.trend_summary
    assert report.quality is not None
    assert report.red_flags is not None
    assert report.valuation is not None
    assert report.combined is not None
    assert report.events is not None


def test_the_report_separates_risks_by_kind():
    report = build_report(F.deteriorating_company(), ["SEBI issues show-cause notice to TestCo"])
    risks = report.risks
    assert risks.financial, "a deteriorating company must produce financial risks"
    assert risks.technical, "a cross-view conflict belongs in the technical risks"
    # Missing data is listed, but it is not counted as a risk OF the company -
    # a gap in the evidence and a flaw in the business are different things.
    assert risks.total == len(risks.financial) + len(risks.valuation) + len(risks.technical) + len(risks.news)
    assert risks.data, "the checks that could not run must still be listed"


def test_the_conclusion_names_strengths_weaknesses_and_what_to_investigate():
    report = build_report(F.deteriorating_company(), ["SEBI issues show-cause notice to TestCo"])
    conclusion = report.conclusion
    assert conclusion.overall_assessment
    assert conclusion.weaknesses
    assert conclusion.risks
    assert conclusion.data_quality
    assert isinstance(conclusion.needs_investigation, list)


def test_the_report_lists_its_sources_and_their_freshness():
    report = build_report(F.growing_company(), ["TestCo bags Rs 1,200 crore order from NHAI"])
    assert report.data_quality.sources
    assert report.data_quality.verdict
    assert report.data_quality.detail


def test_the_report_issues_no_buy_or_sell_verdict():
    report = build_report(F.growing_company(), ["TestCo bags Rs 1,200 crore order from NHAI"])
    text = " ".join(
        [
            report.conclusion.overall_assessment,
            " ".join(report.conclusion.strengths),
            " ".join(report.conclusion.weaknesses),
            report.notice,
        ]
    ).lower()
    for phrase in FORBIDDEN:
        assert phrase not in text, f"a research report must not say '{phrase.strip()}'"


def test_the_report_carries_a_notice_that_it_is_research_not_advice():
    report = build_report(F.growing_company(), ["TestCo bags Rs 1,200 crore order from NHAI"])
    assert report.notice
    assert "not" in report.notice.lower()


def test_a_report_with_nothing_retrieved_still_renders_and_says_why():
    report = build_research_report(
        symbol="NODATA", profile=None, trends=analyse_trends(None),
        quality=assess_quality("NODATA", None),
        red_flags=detect_red_flags("NODATA", None),
        valuation=assess_valuation("NODATA", None),
        combined=None, news=None, news_unavailable="no provider returned anything",
        events=build_event_intelligence(None),
    )
    assert report.conclusion.overall_assessment
    assert report.conclusion.missing_information
    assert report.data_quality.verdict
    assert report.quality.score is None
