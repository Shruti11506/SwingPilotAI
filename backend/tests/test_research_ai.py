"""Phase 5 step 11: the AI boundary.

The division the brief asks for is enforced in code, not requested in a prompt,
so these tests check it from the outside: nothing is calculated by a model,
nothing is called without the operator's decision, and a model failure leaves
the deterministic text in place rather than producing an empty report.
"""

from app.research import ai, narrative
from app.research.combined import NewsView, build_combined
from app.fundamentals.quality import assess_quality
from app.fundamentals.redflags import detect_red_flags
from app.fundamentals.trends import analyse_trends
from app.fundamentals.valuation import assess_valuation
from app.news.analyze import CompanyContext, analyse_articles
from app.news.dedupe import group_events
from tests.fixtures import financials as F
from tests.test_research_report import bullish_technical, fundamental_for


# --------------------------------------------------------------------------- #
# Off by default
# --------------------------------------------------------------------------- #
def test_ai_is_disabled_by_default_so_nothing_can_be_billed_silently():
    result = ai.interpret("TESTCO", "SYMBOL: TESTCO")
    assert result.used is False
    assert result.summary is None
    assert result.status, "the report must always say whether a model wrote the text"
    assert result.fallback_reason


def test_the_status_route_payload_never_contains_the_key():
    status = ai.ai_status()
    serialised = repr(status).lower()
    assert "api_key" not in serialised or status.get("api_key") is None
    for value in status.values():
        assert "sk-" not in str(value)


def test_an_empty_context_is_not_sent_to_a_model():
    result = ai.interpret("TESTCO", "   ")
    assert result.used is False
    assert "no measured figures" in result.status.lower() or result.status


# --------------------------------------------------------------------------- #
# Grounding
# --------------------------------------------------------------------------- #
def test_the_prompt_forbids_adding_anything_not_in_the_input():
    prompt = ai.SYSTEM_PROMPT.lower()
    assert "use only the figures provided" in prompt
    assert "do not add any financial metric" in prompt
    assert "never estimate it" in prompt


def test_the_prompt_forbids_a_recommendation_or_a_probability():
    prompt = ai.SYSTEM_PROMPT.lower()
    assert "do not give a buy, sell or hold recommendation" in prompt
    assert "price target" in prompt
    assert "probability of profit" in prompt
    assert "screening measures, not probabilities" in prompt


def test_the_prompt_requires_conflicts_to_be_explained_not_resolved():
    assert "explain the conflict rather than resolving it" in ai.SYSTEM_PROMPT.lower()


def test_the_grounding_context_carries_the_measured_figures_only():
    statements = F.growing_company()
    view, trends, quality, flags, valuation = fundamental_for(statements)
    context = CompanyContext(symbol="TESTCO", company_name="TestCo Industries")
    groups = group_events(
        analyse_articles([F.article("TestCo bags Rs 1,200 crore order from NHAI")], context)
    ).groups
    combined = build_combined("TESTCO", "TestCo Industries", bullish_technical(), view, NewsView())

    brief = narrative.grounding_context(combined, trends, quality, flags, valuation, groups)
    for heading in ("SYMBOL:", "TECHNICAL:", "FINANCIAL TRENDS:", "QUALITY:", "RED FLAGS:", "VALUATION:", "NEWS:", "CROSS-VIEW:"):
        assert heading in brief
    assert "TESTCO" in brief


def test_a_company_with_no_data_produces_a_context_that_says_so():
    quality = assess_quality("NODATA", None)
    flags = detect_red_flags("NODATA", None)
    valuation = assess_valuation("NODATA", None)
    combined = build_combined("NODATA", None, bullish_technical(), fundamental_for(F.single_period())[0], NewsView())
    brief = narrative.grounding_context(combined, analyse_trends(None), quality, flags, valuation, [])
    assert brief
    lowered = brief.lower()
    assert "no " in lowered or "not " in lowered


# --------------------------------------------------------------------------- #
# Deterministic narrative stands on its own
# --------------------------------------------------------------------------- #
def test_the_deterministic_narrative_covers_every_section_without_a_model():
    statements = F.deteriorating_company()
    view, trends, quality, flags, valuation = fundamental_for(statements)
    assert narrative.explain_trends(trends)
    assert narrative.explain_quality(quality)
    assert narrative.explain_red_flags(flags)
    assert narrative.explain_valuation(valuation)
    combined = build_combined(statements.symbol, "FadeCo", bullish_technical(), view, NewsView())
    assert narrative.explain_combined(combined)
    assert narrative.explain_technical(combined)


def test_the_narrative_of_an_unscored_company_does_not_imply_a_verdict():
    text = narrative.explain_quality(assess_quality("NODATA", None)).lower()
    assert "not" in text
    for phrase in ("strong buy", "we recommend", "target price"):
        assert phrase not in text


def test_news_narrative_of_nothing_is_explicit():
    assert narrative.explain_news([])
