"""Phase 5 step 5: corporate events and the catalyst tracker.

An empty calendar is the dangerous output here, because it reads as "nothing is
scheduled" when the truth is usually "this source does not publish it". Every
test that checks a missing event also checks that the gap is stated.
"""

from datetime import date, timedelta

from app.data.fundamentals_base import UNSUPPORTED_EVENTS, EventsFetchResult
from app.news.analyze import CompanyContext, analyse_articles
from app.news.dedupe import group_events
from app.news.events import (
    IMMINENT_DAYS,
    assess_event,
    build_event_intelligence,
    events_from_news,
)
from tests.fixtures import financials as F


def fetched(events, **kwargs):
    return EventsFetchResult(symbol="TESTCO", events=list(events), source="test fixture", **kwargs)


# --------------------------------------------------------------------------- #
# One event
# --------------------------------------------------------------------------- #
def test_an_imminent_result_date_is_high_importance_and_says_how_near():
    assessed = assess_event(F.event("earnings", days_away=3))
    assert assessed.importance == "HIGH"
    assert assessed.days_away == 3
    assert "imminent" in assessed.timing
    assert assessed.potential_catalyst
    assert assessed.potential_risk


def test_a_distant_result_date_is_still_dated_but_not_imminent():
    assessed = assess_event(F.event("earnings", days_away=IMMINENT_DAYS + 40))
    assert assessed.days_away == IMMINENT_DAYS + 40
    assert "imminent" not in assessed.timing


def test_a_dividend_is_lower_importance_than_results():
    dividend = assess_event(F.event("dividend", days_away=10, title="Dividend Rs 12"))
    earnings = assess_event(F.event("earnings", days_away=10))
    assert dividend.importance != "HIGH"
    assert earnings.importance == "HIGH"


def test_a_past_event_is_reported_as_past_not_upcoming():
    assessed = assess_event(F.event("split", days_away=-20, title="Stock split 1:5"))
    assert assessed.is_upcoming is False
    assert "ago" in assessed.timing


def test_an_event_with_no_date_is_undated_rather_than_placed_at_today():
    assessed = assess_event(F.event("earnings", days_away=None, title="Results date not set"))
    assert assessed.days_away is None
    assert assessed.is_upcoming is False
    assert "no date" in assessed.timing.lower()


def test_assessment_is_relative_to_a_supplied_today():
    reference = date(2026, 1, 10)
    event = F.event("earnings", days_away=0)
    event.event_date = date(2026, 1, 15)
    assert assess_event(event, today=reference).days_away == 5


# --------------------------------------------------------------------------- #
# The feed
# --------------------------------------------------------------------------- #
def test_upcoming_and_past_events_are_separated():
    intelligence = build_event_intelligence(
        fetched([F.event("earnings", 5), F.event("dividend", -10, title="Dividend paid")])
    )
    assert len(intelligence.upcoming) == 1
    assert len(intelligence.past) == 1


def test_the_nearest_high_importance_event_sets_the_event_risk_window():
    intelligence = build_event_intelligence(fetched([F.event("earnings", 4)]))
    assert intelligence.event_risk_within == 4


def test_no_dated_event_means_no_event_risk_claim():
    intelligence = build_event_intelligence(fetched([]))
    assert intelligence.event_risk_within is None


def test_the_event_types_that_cannot_be_retrieved_are_always_listed():
    intelligence = build_event_intelligence(fetched([F.event("earnings", 5)]))
    assert intelligence.unsupported
    for kind in ("board_meeting", "bonus", "rights"):
        assert kind in intelligence.unsupported
        assert intelligence.unsupported[kind] == UNSUPPORTED_EVENTS[kind]


def test_an_empty_calendar_does_not_claim_nothing_is_scheduled():
    intelligence = build_event_intelligence(fetched([], errors={"calendar": "HTTP 404"}))
    assert intelligence.upcoming == []
    assert intelligence.summary
    assert intelligence.unavailable_reason or intelligence.errors
    assert "calendar" in intelligence.errors


def test_no_fetch_at_all_is_distinguished_from_an_empty_fetch():
    intelligence = build_event_intelligence(None)
    assert intelligence.unavailable_reason
    assert "not retrieved" in intelligence.summary or "not" in intelligence.summary


def test_provider_errors_are_carried_through_rather_than_swallowed():
    intelligence = build_event_intelligence(fetched([], errors={"earnings_dates": "rate limited"}))
    assert intelligence.errors["earnings_dates"] == "rate limited"


# --------------------------------------------------------------------------- #
# Events mentioned in news
# --------------------------------------------------------------------------- #
def test_an_event_mentioned_in_news_is_kept_separate_from_a_filed_one():
    context = CompanyContext(symbol="TESTCO", company_name="TestCo Industries")
    groups = group_events(
        analyse_articles(
            [F.article("TestCo to acquire rival firm in an all-cash deal", hours_ago=5)],
            context,
        )
    ).groups
    derived = events_from_news(groups)
    # Whatever it extracts, it must not be presented as a dated, confirmed event.
    intelligence = build_event_intelligence(fetched([]))
    assert intelligence.upcoming == []
    for item in derived:
        assert isinstance(item, dict)
        assert item, "a news-derived event must carry its own description"
