"""Phase 5 step 9: fundamental comparison between several stocks."""

from app.fundamentals.compare import (
    COMPARISON_ROWS,
    FundamentalSubject,
    compare_fundamentals,
)
from app.fundamentals.metrics import growth_metrics, period_metrics
from app.fundamentals.quality import assess_quality
from app.fundamentals.redflags import detect_red_flags
from app.fundamentals.trends import analyse_trends
from app.fundamentals.valuation import assess_valuation
from tests.fixtures import financials as F


def subject(statements, name: str) -> FundamentalSubject:
    trends = analyse_trends(statements)
    return FundamentalSubject(
        symbol=statements.symbol,
        name=name,
        quality=assess_quality(statements.symbol, statements, trends),
        valuation=assess_valuation(statements.symbol, F.valuation_inputs(), statements),
        metrics=period_metrics(statements.latest),
        growth=growth_metrics(statements),
        red_flag_counts=detect_red_flags(statements.symbol, statements, trends).counts(),
    )


def comparison():
    return compare_fundamentals(
        [
            subject(F.growing_company(), "GrowCo"),
            subject(F.deteriorating_company(), "FadeCo"),
        ]
    )


def row(result, key: str):
    return next(r for r in result.rows if r.key == key)


def test_every_declared_row_is_produced():
    result = comparison()
    assert [r.key for r in result.rows] == [key for key, *_ in COMPARISON_ROWS]


def test_each_row_has_one_cell_per_symbol():
    result = comparison()
    for item in result.rows:
        assert [cell.symbol for cell in item.cells] == result.symbols


def test_the_better_company_wins_a_higher_is_better_row():
    result = comparison()
    quality = row(result, "quality_score")
    assert quality.higher_is_better is True
    assert quality.best == "GROWCO"


def test_lower_is_better_rows_are_ranked_the_other_way():
    result = comparison()
    leverage = row(result, "debt_to_equity")
    assert leverage.higher_is_better is False
    assert leverage.best == "GROWCO", "the less leveraged company leads this row"


def test_ranks_are_assigned_within_each_row():
    result = comparison()
    ranks = sorted(cell.rank for cell in row(result, "quality_score").cells)
    assert ranks == [1, 2]


def test_a_cell_with_no_value_is_unranked_with_a_reason():
    result = compare_fundamentals(
        [
            subject(F.growing_company(), "GrowCo"),
            subject(F.single_period(), "ThinCo"),
        ]
    )
    growth = row(result, "revenue_growth")
    thin = next(cell for cell in growth.cells if cell.symbol == "THINCO")
    assert thin.value is None
    assert thin.rank is None
    assert thin.reason, "an unranked cell must say why it could not be compared"
    assert "THINCO" in growth.unranked


def test_red_flag_counts_travel_with_the_comparison():
    result = comparison()
    assert result.red_flags["FADECO"]["HIGH"] > 0
    assert result.red_flags["GROWCO"]["HIGH"] == 0


def test_company_names_are_carried_so_the_table_is_readable():
    result = comparison()
    assert result.names["GROWCO"] == "GrowCo"


def test_a_symbol_that_failed_is_reported_rather_than_dropped():
    result = compare_fundamentals(
        [
            subject(F.growing_company(), "GrowCo"),
            FundamentalSubject(symbol="BROKEN", error="provider returned HTTP 503"),
        ]
    )
    assert result.errors["BROKEN"] == "provider returned HTTP 503"
    assert "BROKEN" in result.symbols


def test_the_disclaimer_refuses_to_rank_the_companies_as_investments():
    disclaimer = comparison().disclaimer.lower()
    assert "does not rank the companies as investments" in disclaimer
    assert "better holding" in disclaimer


def test_one_symbol_is_not_a_comparison_and_says_so():
    result = compare_fundamentals([subject(F.growing_company(), "GrowCo")])
    assert result.symbols == ["GROWCO"]
    assert result.rows == [], "a single company cannot be ranked against anything"
    assert any("at least two" in note for note in result.notes)


def test_a_note_about_failures_appears_only_when_something_failed():
    clean = compare_fundamentals([subject(F.growing_company(), "GrowCo")])
    assert not any("failures are listed" in note for note in clean.notes)


def test_comparing_nothing_is_empty_not_an_error():
    result = compare_fundamentals([])
    assert result.symbols == []
