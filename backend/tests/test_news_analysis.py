"""Phase 5 step 4: contextual news analysis.

Keyword sentiment on its own is not analysis, so these tests pin the context
rules: an order is judged against the company's size and execution period, a
negated phrase is not read as its opposite, an unverified report cannot carry
high impact, and a price move since publication is measured rather than assumed.
"""

from datetime import timedelta

from app.news.analyze import (
    CompanyContext,
    analyse_article,
    analyse_articles,
    assess_materiality,
    measure_reaction,
    parse_amounts,
    parse_execution_years,
)
from tests.fixtures import financials as F


def context(**overrides) -> CompanyContext:
    base = dict(
        symbol="TESTCO",
        company_name="TestCo Industries",
        market_cap=70_000_000_000.0,
        annual_revenue=10_000_000_000.0,
        price_history=(),
        sector="Industrials",
    )
    base.update(overrides)
    return CompanyContext(**base)


# --------------------------------------------------------------------------- #
# Amount parsing - Indian and international notation
# --------------------------------------------------------------------------- #
def test_crore_is_parsed_into_rupees():
    amounts = parse_amounts("TestCo bags order worth Rs 1,200 crore")
    assert amounts[0].value == 12_000_000_000.0
    assert amounts[0].currency == "INR"


def test_lakh_is_parsed_into_rupees():
    assert parse_amounts("contract of Rs 50 lakh")[0].value == 5_000_000.0


def test_a_dollar_figure_is_not_silently_converted_to_rupees():
    amount = parse_amounts("deal valued at $500 million")[0]
    assert amount.currency == "USD"
    assert amount.convertible is False
    assert amount.value is None, "an unconverted figure must not pose as rupees"
    assert amount.reason


def test_a_headline_with_no_figure_yields_no_amount():
    assert parse_amounts("TestCo appoints new chief executive officer") == []


def test_execution_period_is_parsed_in_years_and_months():
    assert parse_execution_years("to be executed over 3 years") == 3.0
    assert parse_execution_years("to be completed in 18 months") == 1.5
    assert parse_execution_years("no duration stated") is None


# --------------------------------------------------------------------------- #
# Materiality - size relative to the company
# --------------------------------------------------------------------------- #
def test_an_order_is_measured_against_revenue_not_in_isolation():
    amounts = parse_amounts("order worth Rs 1,200 crore")
    materiality = assess_materiality(amounts, context(), None, "orders_contracts")
    assert materiality.revenue_share_pct == 120.0
    assert materiality.band == "HIGH"


def test_a_multi_year_order_is_annualised_before_being_called_large():
    amounts = parse_amounts("order worth Rs 1,200 crore")
    materiality = assess_materiality(amounts, context(), 3.0, "orders_contracts")
    assert materiality.execution_years == 3.0
    assert materiality.annualised_revenue_share_pct == 40.0
    assert "year" in materiality.detail


def test_the_same_order_is_immaterial_to_a_much_larger_company():
    amounts = parse_amounts("order worth Rs 1,200 crore")
    materiality = assess_materiality(
        amounts, context(annual_revenue=2_000_000_000_000.0), None, "orders_contracts"
    )
    assert materiality.revenue_share_pct is not None
    assert materiality.revenue_share_pct < 1.0
    assert materiality.band == "IMMATERIAL"


def test_materiality_without_a_revenue_figure_says_so():
    amounts = parse_amounts("order worth Rs 1,200 crore")
    materiality = assess_materiality(amounts, context(annual_revenue=None), None, "orders_contracts")
    assert materiality.revenue_share_pct is None
    assert materiality.reason


def test_materiality_is_not_applicable_to_a_management_change():
    materiality = assess_materiality([], context(), None, "management")
    assert materiality.band is None
    assert "not applicable" in materiality.detail.lower()


# --------------------------------------------------------------------------- #
# Market reaction - measured, never assumed
# --------------------------------------------------------------------------- #
def test_a_move_since_publication_is_measured_from_real_closes():
    article = F.article("TestCo bags Rs 1,200 crore order", hours_ago=72)
    reaction = measure_reaction(article, context(price_history=F.price_history([600.0, 605.0, 640.0, 660.0])))
    assert reaction.measured is True
    assert reaction.sessions is not None and reaction.sessions >= 1
    assert reaction.move_pct is not None
    assert reaction.already_reacted is True
    assert "already responded" in reaction.detail


def test_a_small_move_is_not_called_a_reaction():
    article = F.article("TestCo bags an order", hours_ago=72)
    reaction = measure_reaction(article, context(price_history=F.price_history([600.0, 600.5, 601.0, 601.5])))
    assert reaction.measured is True
    assert reaction.already_reacted is False


def test_no_session_since_publication_means_no_measurement():
    article = F.article("TestCo bags an order", hours_ago=1)
    reaction = measure_reaction(article, context(price_history=F.price_history([600.0, 605.0])))
    assert reaction.measured is False
    assert "has not had a chance" in reaction.reason


def test_no_price_history_means_no_measurement():
    reaction = measure_reaction(F.article("TestCo bags an order"), context())
    assert reaction.measured is False
    assert "price history" in reaction.reason


def test_an_article_without_a_timestamp_cannot_be_windowed():
    article = F.article("TestCo bags an order")
    article.published_at = None
    reaction = measure_reaction(article, context(price_history=F.price_history([600.0, 610.0])))
    assert reaction.measured is False
    assert "timestamp" in reaction.reason


# --------------------------------------------------------------------------- #
# Sentiment, impact and horizon
# --------------------------------------------------------------------------- #
def test_an_order_win_reads_positive_and_is_called_a_catalyst():
    analysis = analyse_article(
        F.article("TestCo bags Rs 1,200 crore order from NHAI", tier="company_announcement"),
        context(),
    )
    assert analysis.sentiment == "POSITIVE"
    assert "catalyst" in analysis.catalyst_or_risk


def test_a_regulatory_notice_reads_negative_and_is_called_a_risk():
    analysis = analyse_article(
        F.article("SEBI issues show-cause notice to TestCo over disclosure lapses", tier="exchange_filing"),
        context(),
    )
    assert analysis.sentiment == "NEGATIVE"
    assert "risk" in analysis.catalyst_or_risk


def test_an_adverse_order_being_quashed_reads_positive_not_negative():
    # Matching "penalty" alone reported a win against the regulator as a loss.
    for headline in (
        "Court quashes penalty against TestCo, no fine imposed",
        "Delhi High Court quashes tax demand against TestCo",
        "Tribunal sets aside the ban on TestCo",
    ):
        analysis = analyse_article(F.article(headline), context())
        assert analysis.sentiment == "POSITIVE", headline


def test_an_adverse_order_that_was_not_reversed_still_reads_negative():
    for headline in (
        "SEBI issues show-cause notice to TestCo over disclosure lapses",
        "SEBI imposes Rs 5 crore penalty on TestCo",
    ):
        analysis = analyse_article(F.article(headline), context())
        assert analysis.sentiment == "NEGATIVE", headline


def test_an_unverified_report_cannot_carry_high_impact_or_high_confidence():
    analysis = analyse_article(
        F.article("Rumour: TestCo may be planning a stake sale, say sources", tier="unverified"),
        context(),
    )
    assert analysis.impact != "HIGH"
    assert analysis.confidence == "low"
    assert "Unverified" in analysis.source_reliability


def test_the_source_tier_travels_with_every_analysis():
    for tier, expected in (
        ("exchange_filing", "Official exchange filing"),
        ("company_announcement", "Company announcement"),
        ("established_outlet", "Established news outlet"),
        ("aggregator", "News aggregator"),
    ):
        analysis = analyse_article(F.article("TestCo reports results", tier=tier), context())
        assert analysis.source_reliability == expected


def test_a_large_order_at_a_credible_tier_reaches_high_impact():
    analysis = analyse_article(
        F.article("TestCo bags Rs 1,200 crore order from NHAI", tier="company_announcement"),
        context(),
    )
    assert analysis.impact == "HIGH"


def test_every_analysis_explains_itself_and_states_relevance():
    analysis = analyse_article(F.article("TestCo bags Rs 1,200 crore order"), context())
    assert analysis.explanation
    assert analysis.company_relevance
    assert analysis.horizon in {"SHORT-TERM", "MEDIUM-TERM", "LONG-TERM"}
    assert analysis.direction_cues is not None


def test_an_article_about_another_company_is_marked_less_relevant():
    analysis = analyse_article(F.article("Unrelated Corp wins a highway order"), context())
    assert analysis.company_relevance != "primary subject"


def test_analyse_articles_returns_one_analysis_per_article():
    articles = [F.article("TestCo bags an order"), F.article("TestCo appoints a new CFO")]
    assert len(analyse_articles(articles, context())) == 2
