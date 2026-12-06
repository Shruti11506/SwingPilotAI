"""Phase 5 step 4: news deduplication.

One event carried by five outlets is one catalyst. Collapsing it is only safe
if attribution survives, so these tests check the grouping, the figures that
drive it, and that every outlet is still named afterwards.
"""

from datetime import timedelta

from app.news.analyze import CompanyContext, analyse_articles
from app.news.dedupe import (
    MAX_HOURS_APART,
    SIMILARITY_THRESHOLD,
    group_events,
    impact_counts,
    is_duplicate,
    jaccard,
    numeric_signature,
    sentiment_counts,
    similarity,
)
from tests.fixtures import financials as F

CONTEXT = CompanyContext(
    symbol="TESTCO", company_name="TestCo Industries",
    market_cap=70_000_000_000.0, annual_revenue=10_000_000_000.0,
)


def grouped(articles):
    return group_events(analyse_articles(articles, CONTEXT))


# --------------------------------------------------------------------------- #
# Similarity primitives
# --------------------------------------------------------------------------- #
def test_similarity_is_high_for_the_same_story_reworded():
    score = similarity(
        "TestCo bags Rs 1200 crore order from NHAI",
        "TestCo wins Rs 1200 crore NHAI highway order",
    )
    assert score > SIMILARITY_THRESHOLD


def test_similarity_is_low_for_unrelated_stories():
    score = similarity(
        "TestCo bags Rs 1200 crore order from NHAI",
        "TestCo appoints new chief financial officer",
    )
    assert score < SIMILARITY_THRESHOLD


def test_identical_text_is_fully_similar():
    assert similarity("same headline", "same headline") == 1.0
    assert jaccard("same headline", "same headline") == 1.0


def test_the_numeric_signature_picks_up_the_figure_in_a_headline():
    assert numeric_signature("order of Rs 1,200 crore")
    assert numeric_signature("no figures here") == set()


def test_the_same_figure_lowers_the_similarity_needed_to_match():
    # Two wordings that share an unusual figure are the same event even when
    # the phrasing barely overlaps.
    left = F.article("TestCo order win: 1,200 crore", hours_ago=2)
    right = F.article("Highways authority awards 1,200 crore contract", hours_ago=3)
    duplicate, reason = is_duplicate(left, right)
    assert duplicate is True
    assert reason


# --------------------------------------------------------------------------- #
# Pairwise rules
# --------------------------------------------------------------------------- #
def test_two_unrelated_articles_are_not_duplicates():
    duplicate, _ = is_duplicate(
        F.article("TestCo bags Rs 1,200 crore order from NHAI"),
        F.article("TestCo appoints new chief financial officer"),
    )
    assert duplicate is False


def test_the_same_story_far_apart_in_time_is_a_separate_event():
    old = F.article("TestCo bags Rs 1,200 crore order from NHAI", hours_ago=MAX_HOURS_APART + 48)
    new = F.article("TestCo bags Rs 1,200 crore order from NHAI", hours_ago=1)
    duplicate, _ = is_duplicate(old, new)
    assert duplicate is False, "a repeat months later may be a genuinely new order"


# --------------------------------------------------------------------------- #
# Grouping
# --------------------------------------------------------------------------- #
def test_three_outlets_on_one_event_collapse_to_one_catalyst():
    result = grouped(
        [
            F.article("TestCo bags Rs 1,200 crore order from NHAI", provider="Wire A", hours_ago=3),
            F.article("TestCo wins Rs 1,200 crore NHAI highway order", provider="Wire B", hours_ago=4),
            F.article("TestCo secures 1,200 crore order from highways authority", provider="Wire C", hours_ago=5),
            F.article("TestCo appoints new chief financial officer", provider="Wire A", hours_ago=10),
        ]
    )
    assert result.unique_events == 2
    assert result.duplicates_removed == 2
    assert "counted once" in result.note.lower() or "duplicate" in result.note.lower()


def test_attribution_survives_grouping():
    result = grouped(
        [
            F.article("TestCo bags Rs 1,200 crore order from NHAI", provider="Wire A", hours_ago=3),
            F.article("TestCo wins Rs 1,200 crore NHAI highway order", provider="Wire B", hours_ago=4),
        ]
    )
    group = result.groups[0]
    assert group.source_count == 2
    assert set(group.attribution) == {"Wire A", "Wire B"}
    assert len(group.members) == 2
    assert "Counted once" in group.summary


def test_several_independent_outlets_count_as_corroboration():
    result = grouped(
        [
            F.article("TestCo bags Rs 1,200 crore order from NHAI", provider="Wire A", hours_ago=3),
            F.article("TestCo wins Rs 1,200 crore NHAI highway order", provider="Wire B", hours_ago=4),
        ]
    )
    assert result.groups[0].corroborated is True


def test_one_outlet_repeating_itself_is_not_corroboration():
    result = grouped(
        [
            F.article("TestCo bags Rs 1,200 crore order from NHAI", provider="Wire A", hours_ago=3),
            F.article("TestCo wins Rs 1,200 crore NHAI highway order", provider="Wire A", hours_ago=4),
        ]
    )
    assert result.groups[0].corroborated is False


def test_the_group_adopts_the_most_authoritative_tier_available():
    result = grouped(
        [
            F.article("TestCo bags Rs 1,200 crore order from NHAI", provider="Aggregator", hours_ago=3, tier="aggregator"),
            F.article("TestCo wins Rs 1,200 crore NHAI highway order", provider="Exchange", hours_ago=4, tier="exchange_filing"),
        ]
    )
    assert result.groups[0].best_tier == "exchange_filing"


def test_one_analysis_per_event_is_what_the_counts_use():
    result = grouped(
        [
            F.article("TestCo bags Rs 1,200 crore order from NHAI", provider="Wire A", hours_ago=3),
            F.article("TestCo wins Rs 1,200 crore NHAI highway order", provider="Wire B", hours_ago=4),
        ]
    )
    assert len(result.analyses()) == result.unique_events == 1


def test_sentiment_and_impact_counts_cover_every_group():
    result = grouped(
        [
            F.article("TestCo bags Rs 1,200 crore order from NHAI", hours_ago=3),
            F.article("SEBI issues show-cause notice to TestCo", hours_ago=6),
        ]
    )
    assert sum(sentiment_counts(result.groups).values()) == result.unique_events
    assert sum(impact_counts(result.groups).values()) == result.unique_events


def test_grouping_nothing_is_an_empty_result_not_an_error():
    result = group_events([])
    assert result.groups == []
    assert result.unique_events == 0
    assert result.duplicates_removed == 0
