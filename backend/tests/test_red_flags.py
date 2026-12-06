"""Phase 5 step 2: financial red-flag detection.

Two failure modes matter more than any individual flag. One is inventing a flag
the data does not support. The other is an empty flag list on a half-retrieved
statement set, which reads as a clean bill of health - so the checks that could
NOT run are asserted just as hard as the ones that did.
"""

from app.data.fundamentals_base import UNSUPPORTED_METRICS
from app.fundamentals.redflags import SEVERITY_RANK, detect_red_flags
from app.fundamentals.trends import analyse_trends
from tests.fixtures import financials as F


def report_for(statements):
    return detect_red_flags(statements.symbol, statements, analyse_trends(statements))


def keys(report):
    return {flag.key for flag in report.flags}


# --------------------------------------------------------------------------- #
# Detection
# --------------------------------------------------------------------------- #
def test_a_healthy_company_raises_no_serious_flag():
    report = report_for(F.growing_company())
    assert report.highest_severity in {None, "LOW"}
    assert not [f for f in report.flags if f.severity == "HIGH"]


def test_high_leverage_is_flagged_with_its_inputs():
    report = report_for(F.deteriorating_company())
    assert "high_debt" in keys(report)
    flag = next(f for f in report.flags if f.key == "high_debt")
    assert flag.severity == "HIGH"
    assert flag.metrics["debt_to_equity"] == 3.0
    assert flag.metrics["total_debt"] == 900.0
    assert flag.period


def test_negative_operating_cash_flow_is_flagged():
    report = report_for(F.deteriorating_company())
    assert "negative_operating_cash_flow" in keys(report)


def test_weak_cash_conversion_is_flagged_separately_from_negative_cash():
    report = report_for(F.deteriorating_company())
    assert "weak_cash_conversion" in keys(report)


def test_declining_revenue_and_profit_are_separate_flags():
    found = keys(report_for(F.deteriorating_company()))
    assert "declining_revenue" in found
    assert "declining_profit" in found


def test_margin_deterioration_is_measured_in_percentage_points():
    report = report_for(F.deteriorating_company())
    flag = next(f for f in report.flags if f.key == "margin_deterioration")
    assert "net_margin_change_pp" in flag.metrics
    assert flag.metrics["net_margin_change_pp"] < 0


def test_poor_returns_on_capital_are_flagged():
    found = keys(report_for(F.deteriorating_company()))
    assert "poor_roe" in found
    assert "poor_roce" in found


def test_weak_interest_coverage_is_flagged():
    report = report_for(F.deteriorating_company())
    flag = next(f for f in report.flags if f.key == "weak_interest_coverage")
    assert flag.severity == "HIGH"
    assert flag.metrics["interest_coverage"] < 1.5


def test_profit_growth_without_cash_support_is_flagged():
    diverging = F.statements(
        [
            F.period(F.FY_ENDS[0], revenue=1000.0, net_income=200.0, operating_cash_flow=15.0,
                     equity=600.0, total_debt=100.0),
            F.period(F.FY_ENDS[1], revenue=900.0, net_income=150.0, operating_cash_flow=55.0,
                     equity=550.0, total_debt=100.0),
            F.period(F.FY_ENDS[2], revenue=800.0, net_income=110.0, operating_cash_flow=90.0,
                     equity=500.0, total_debt=100.0),
            F.period(F.FY_ENDS[3], revenue=700.0, net_income=80.0, operating_cash_flow=80.0,
                     equity=460.0, total_debt=100.0),
        ]
    )
    found = keys(report_for(diverging))
    assert "weak_cash_conversion" in found or "profit_without_cash" in found


# --------------------------------------------------------------------------- #
# Honesty about what was not examined
# --------------------------------------------------------------------------- #
def test_promoter_holding_is_always_listed_as_a_check_that_cannot_run():
    report = report_for(F.growing_company())
    skipped = {check.key for check in report.checks_skipped}
    assert any(key.startswith("promoter") for key in skipped)
    reasons = " ".join(check.reason for check in report.checks_skipped)
    assert UNSUPPORTED_METRICS["promoter_holding"][:40] in reasons


def test_no_statements_means_nothing_was_examined_not_nothing_was_wrong():
    report = detect_red_flags("NODATA", F.empty_statements())
    assert report.flags == []
    assert "not a clean bill of health" in report.summary
    assert report.checks_skipped


def test_none_statements_are_handled_without_raising():
    report = detect_red_flags("NODATA", None)
    assert report.flags == []
    assert report.summary


def test_a_check_with_no_inputs_is_skipped_with_a_reason():
    sparse = F.statements([F.period(F.FY_ENDS[0], revenue=500.0)])
    report = report_for(sparse)
    assert report.checks_skipped
    for check in report.checks_skipped:
        assert check.reason, f"{check.key} was skipped without saying why"


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #
def test_counts_match_the_flags_raised():
    report = report_for(F.deteriorating_company())
    counts = report.counts()
    assert counts["HIGH"] + counts["MEDIUM"] + counts["LOW"] == len(report.flags)
    assert counts["HIGH"] > 0


def test_highest_severity_is_the_worst_flag():
    report = report_for(F.deteriorating_company())
    worst = max(SEVERITY_RANK[f.severity] for f in report.flags)
    assert SEVERITY_RANK[report.highest_severity] == worst


def test_every_flag_carries_severity_evidence_and_confidence():
    report = report_for(F.deteriorating_company())
    for flag in report.flags:
        assert flag.severity in SEVERITY_RANK
        assert flag.explanation
        assert flag.confidence in {"low", "medium", "high"}
        assert flag.metrics, f"{flag.key} cites no supporting metric"


def test_the_summary_states_how_many_checks_ran_and_how_many_did_not():
    report = report_for(F.deteriorating_company())
    assert str(len(report.checks_performed)) in report.summary
    assert "could not run" in report.summary
