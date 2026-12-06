"""Phase 5 step 12: financial arithmetic, missing values and zero denominators.

The rule these tests defend is that a number is produced only when it means
something. A ratio with a zero or negative base, a percentage from a loss, or a
figure the provider never sent must come back as None with a reason attached -
never as 0.0, never as infinity, and never as a plausible-looking number.
"""

from datetime import date

from app.fundamentals.metrics import (
    cagr_pct,
    growth_metric,
    growth_metrics,
    growth_pct,
    metric_table,
    period_metrics,
    safe_div,
    series_for,
)
from tests.fixtures import financials as F


# --------------------------------------------------------------------------- #
# Primitives
# --------------------------------------------------------------------------- #
def test_safe_div_refuses_zero_denominator():
    assert safe_div(10.0, 0.0) is None
    assert safe_div(10.0, None) is None
    assert safe_div(None, 10.0) is None
    assert safe_div(10.0, 4.0) == 2.5


def test_growth_percent_from_a_normal_base():
    value, reason, direction = growth_pct(110.0, 100.0)
    assert value == 10.0
    assert reason is None
    assert direction == "up"


def test_growth_percent_is_withheld_when_the_base_is_a_loss():
    value, reason, direction = growth_pct(50.0, -10.0)
    assert value is None, "a percentage from a negative base is arithmetic, not information"
    assert "not meaningful" in reason
    assert direction == "turned_positive"


def test_growth_percent_is_withheld_when_the_base_is_near_zero():
    value, reason, _ = growth_pct(5.0, 0.5)
    assert value is None
    assert "too small" in reason


def test_growth_percent_reports_a_missing_period_rather_than_guessing():
    value, reason, direction = growth_pct(100.0, None)
    assert value is None
    assert "missing" in reason
    assert direction is None


def test_eps_keeps_a_lower_growth_floor_than_rupee_aggregates():
    # EPS of 0.40 is an ordinary figure, so the monetary floor must not suppress it.
    value, reason, _ = growth_pct(0.60, 0.40, min_base=0.01)
    assert value is not None and round(value, 1) == 50.0
    assert reason is None


def test_cagr_refuses_non_positive_endpoints():
    assert cagr_pct(1000.0, 0.0, 3) is None
    assert cagr_pct(-10.0, 100.0, 3) is None
    assert cagr_pct(1000.0, 660.0, 0) is None
    value = cagr_pct(1000.0, 660.0, 3)
    assert value is not None and 14.0 < value < 15.5


# --------------------------------------------------------------------------- #
# Period labelling - Indian fiscal year
# --------------------------------------------------------------------------- #
def test_period_label_uses_the_indian_fiscal_year():
    assert F.period(date(2025, 3, 31)).label == "FY2025"
    assert F.period(date(2025, 6, 30), kind="quarterly").label == "Q1 FY2026"
    assert F.period(date(2024, 12, 31), kind="quarterly").label == "Q3 FY2025"
    assert F.period(date(2025, 3, 31), kind="trailing").label == "Trailing 12m"


# --------------------------------------------------------------------------- #
# Per-period ratios
# --------------------------------------------------------------------------- #
def test_ratios_from_a_complete_period():
    metrics = period_metrics(F.growing_company().latest)
    assert metrics["operating_margin"].value == 20.0
    assert round(metrics["net_margin"].value, 6) == 14.0  # float noise, not a rounding rule
    assert metrics["roe"].value == 20.0
    assert round(metrics["debt_to_equity"].value, 3) == 0.286
    assert metrics["interest_coverage"].value == 20.0


def test_roce_is_computed_and_labelled_as_computed():
    roce = period_metrics(F.growing_company().latest)["roce"]
    # EBIT 200 over capital employed (1200 - 200) = 20%.
    assert roce.value == 20.0
    assert "computed" in roce.label.lower()
    assert roce.inputs["capital_employed"] == 1000.0


def test_a_zero_denominator_yields_no_value_and_a_reason():
    zero = F.statements([F.period(F.FY_ENDS[0], revenue=0.0, net_income=10.0, equity=0.0)])
    metrics = period_metrics(zero.latest)
    assert metrics["net_margin"].value is None
    assert "zero" in metrics["net_margin"].reason
    assert metrics["roe"].value is None


def test_negative_equity_blocks_roe_and_leverage_rather_than_printing_a_number():
    negative = F.statements(
        [F.period(F.FY_ENDS[0], revenue=100.0, net_income=10.0, equity=-50.0, total_debt=80.0)]
    )
    metrics = period_metrics(negative.latest)
    for key in ("roe", "debt_to_equity"):
        assert metrics[key].value is None
        assert metrics[key].direction == "negative_equity"
        assert "negative" in metrics[key].reason


def test_no_interest_expense_means_coverage_is_not_reported():
    none_owed = F.statements([F.period(F.FY_ENDS[0], ebit=50.0, interest_expense=0.0, revenue=100.0)])
    coverage = period_metrics(none_owed.latest)["interest_coverage"]
    assert coverage.value is None
    assert coverage.reason


def test_net_debt_says_when_it_is_really_gross_debt():
    no_cash = F.statements([F.period(F.FY_ENDS[0], total_debt=300.0)])
    net_debt = period_metrics(no_cash.latest)["net_debt"]
    assert net_debt.value == 300.0
    assert "gross debt" in net_debt.reason


def test_net_debt_subtracts_cash_when_cash_is_reported():
    metrics = period_metrics(F.growing_company().latest)
    assert metrics["net_debt"].value == 50.0  # 200 debt - 150 cash
    assert metrics["net_debt"].reason is None


def test_a_field_the_provider_never_sent_is_reported_as_not_reported():
    sparse = F.statements([F.period(F.FY_ENDS[0], revenue=100.0)])
    ebitda = period_metrics(sparse.latest)["ebitda"]
    assert ebitda.value is None
    assert "not reported" in ebitda.reason


def test_period_metrics_of_nothing_is_empty_not_zeroed():
    assert period_metrics(None) == {}


# --------------------------------------------------------------------------- #
# Growth across periods
# --------------------------------------------------------------------------- #
def test_annual_growth_compares_consecutive_years():
    growth = growth_metrics(F.growing_company())["revenue_growth"]
    assert round(growth.value, 2) == 14.94  # 1000 over 870
    assert growth.unit == "%"


def test_quarterly_growth_compares_year_on_year_not_sequentially():
    quarterly = F.quarterly_company()
    growth = growth_metric(quarterly, "revenue", "Revenue")
    # Q2 FY2026 revenue 300 against the same quarter a year earlier, 240.
    assert round(growth.value, 1) == 25.0


def test_growth_needs_two_periods():
    growth = growth_metrics(F.single_period())["revenue_growth"]
    assert growth.value is None
    assert growth.reason


def test_growth_on_an_empty_statement_set_is_absent_not_zero():
    growth = growth_metrics(F.empty_statements())["revenue_growth"]
    assert growth.value is None


# --------------------------------------------------------------------------- #
# Series shaped for charts
# --------------------------------------------------------------------------- #
def test_series_is_oldest_first_for_charting():
    series = series_for(F.growing_company(), "revenue")
    assert [label for label, _ in series] == ["FY2022", "FY2023", "FY2024", "FY2025"]
    assert [value for _, value in series] == [660.0, 760.0, 870.0, 1000.0]


def test_series_preserves_a_hole_as_none():
    mixed = F.statements(
        [
            F.period(F.FY_ENDS[0], revenue=100.0, ebitda=20.0),
            F.period(F.FY_ENDS[1], revenue=90.0),  # no ebitda this year
        ]
    )
    assert [value for _, value in series_for(mixed, "ebitda")] == [None, 20.0]


def test_series_of_nothing_is_empty():
    assert series_for(F.empty_statements(), "revenue") == []


def test_metric_table_spans_every_period():
    table = metric_table(F.growing_company(), ("net_margin", "roe"))
    assert set(table) == {"net_margin", "roe"}
    assert len(table["net_margin"]) == 4
    assert round(table["net_margin"][0][1], 1) == 10.0  # oldest first
