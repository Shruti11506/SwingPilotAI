"""Phase 7 sections 8, 9 and 10: loss limits and drawdown protection."""

from datetime import date, timedelta

from app.risk.drawdown import evaluate_drawdown
from app.risk.inputs import ClosedTrade, EquityPoint, PortfolioState, Position
from app.risk.limits import evaluate_loss_limits, trading_blocked_by_losses
from app.risk.profile import RiskProfile


def profile(**kw) -> RiskProfile:
    base = dict(total_capital=100_000, max_daily_loss_pct=3.0, max_weekly_loss_pct=6.0)
    base.update(kw)
    return RiskProfile(**base)


# --------------------------------------------------------------------------- #
# Loss limits (sections 8, 9)
# --------------------------------------------------------------------------- #
def test_daily_loss_buckets_only_todays_trades():
    today = date(2026, 11, 30)
    pf = PortfolioState(closed_trades=[
        ClosedTrade("A", -2000, today),
        ClosedTrade("B", -500, today - timedelta(days=1)),  # yesterday, excluded
    ])
    daily = evaluate_loss_limits(pf, profile(), today=today)[0]
    assert daily.loss_so_far == 2000
    assert daily.state == "ok"


def test_a_daily_loss_at_the_limit_blocks_new_positions():
    today = date(2026, 11, 30)
    pf = PortfolioState(closed_trades=[ClosedTrade("A", -3000, today)])
    limits = evaluate_loss_limits(pf, profile(), today=today)
    daily = limits[0]
    assert daily.state == "blocked"
    assert daily.blocks_new_positions
    assert "reset" in daily.reason.lower()
    assert trading_blocked_by_losses(limits) is daily


def test_a_daily_loss_over_the_limit_is_still_blocked():
    today = date(2026, 11, 30)
    pf = PortfolioState(closed_trades=[ClosedTrade("A", -5000, today)])
    daily = evaluate_loss_limits(pf, profile(), today=today)[0]
    assert daily.utilization_pct > 100
    assert daily.blocks_new_positions


def test_a_profitable_day_uses_no_loss_capacity():
    today = date(2026, 11, 30)
    pf = PortfolioState(closed_trades=[ClosedTrade("A", 4000, today)])
    daily = evaluate_loss_limits(pf, profile(), today=today)[0]
    assert daily.loss_so_far == 0.0
    assert daily.remaining_capacity == daily.limit_amount


def test_weekly_uses_an_iso_week_boundary():
    # Monday 2026-11-30: its ISO week is Nov 30 - Dec 6.
    today = date(2026, 11, 30)
    pf = PortfolioState(closed_trades=[
        ClosedTrade("A", -1000, today),
        ClosedTrade("B", -1000, date(2026, 11, 27)),  # previous week (Friday)
    ])
    weekly = evaluate_loss_limits(pf, profile(), today=today)[1]
    assert weekly.window_start == date(2026, 11, 30)
    assert weekly.loss_so_far == 1000  # only this week's trade


def test_unrealized_is_excluded_from_loss_limits_by_default():
    today = date(2026, 11, 30)
    pf = PortfolioState(
        positions=[Position("A.NS", 100, 1000, current_price=960)],  # -4000 unrealised
        closed_trades=[], as_of=today,
    )
    daily = evaluate_loss_limits(pf, profile(), today=today)[0]
    assert daily.unrealized_pnl is None
    assert daily.loss_so_far == 0.0


def test_unrealized_is_included_when_policy_says_so():
    today = date(2026, 11, 30)
    pf = PortfolioState(
        positions=[Position("A.NS", 100, 1000, current_price=960)],  # -4000
        as_of=today,
    )
    daily = evaluate_loss_limits(pf, profile(include_unrealized_in_loss_limits=True), today=today)[0]
    assert daily.unrealized_pnl == -4000
    assert daily.loss_so_far == 4000
    assert daily.blocks_new_positions  # 4000 > 3000 limit


def test_reset_date_is_the_day_after_the_window():
    today = date(2026, 11, 30)
    pf = PortfolioState(closed_trades=[ClosedTrade("A", -3000, today)])
    daily = evaluate_loss_limits(pf, profile(), today=today)[0]
    assert "2026-12-01" in daily.reason  # resets tomorrow


# --------------------------------------------------------------------------- #
# Drawdown (section 10)
# --------------------------------------------------------------------------- #
def test_drawdown_is_measured_from_the_peak():
    pf = PortfolioState(
        equity_curve=[EquityPoint(date(2026, 11, 20), 100_000), EquityPoint(date(2026, 11, 25), 110_000),
                      EquityPoint(date(2026, 11, 30), 99_000)],
        initial_capital=100_000,
    )
    dd = evaluate_drawdown(pf, profile())
    assert dd.peak_equity == 110_000
    assert dd.current_equity == 99_000
    assert round(dd.drawdown_pct, 1) == 10.0


def test_drawdown_thresholds_select_the_action():
    base = profile(drawdown_caution_pct=5.0, drawdown_reduced_risk_pct=10.0, drawdown_block_pct=15.0)

    def dd_for(current):
        pf = PortfolioState(
            equity_curve=[EquityPoint(date(2026, 11, 20), 100_000), EquityPoint(date(2026, 11, 30), current)],
            initial_capital=100_000,
        )
        return evaluate_drawdown(pf, base)

    assert dd_for(99_000).action == "normal"      # 1%
    assert dd_for(93_000).action == "caution"     # 7%
    assert dd_for(88_000).action == "reduced_risk"  # 12%
    assert dd_for(80_000).action == "trading_blocked"  # 20%


def test_reduced_risk_scales_the_risk_factor():
    pf = PortfolioState(
        equity_curve=[EquityPoint(date(2026, 11, 20), 100_000), EquityPoint(date(2026, 11, 30), 88_000)],
        initial_capital=100_000,
    )
    dd = evaluate_drawdown(pf, profile(reduced_risk_factor=0.5, drawdown_reduced_risk_pct=10.0, drawdown_block_pct=15.0))
    assert dd.action == "reduced_risk"
    assert dd.risk_factor == 0.5
    assert not dd.blocks_new_positions


def test_a_hard_block_stops_new_positions():
    pf = PortfolioState(
        equity_curve=[EquityPoint(date(2026, 11, 20), 100_000), EquityPoint(date(2026, 11, 30), 82_000)],
        initial_capital=100_000,
    )
    dd = evaluate_drawdown(pf, profile(drawdown_block_pct=15.0))
    assert dd.action == "trading_blocked"
    assert dd.blocks_new_positions
    assert dd.risk_factor == 0.0


def test_max_drawdown_tracks_the_worst_trough():
    pf = PortfolioState(equity_curve=[
        EquityPoint(date(2026, 11, 1), 100_000),
        EquityPoint(date(2026, 11, 10), 80_000),   # -20% trough
        EquityPoint(date(2026, 11, 20), 95_000),   # recovered somewhat
        EquityPoint(date(2026, 11, 30), 98_000),
    ])
    dd = evaluate_drawdown(pf, profile())
    assert dd.max_drawdown_pct >= 20.0
    assert dd.drawdown_pct < dd.max_drawdown_pct  # currently better than the worst


def test_recovery_is_not_assumed_without_data():
    pf = PortfolioState()  # no equity curve, no positions
    dd = evaluate_drawdown(pf, profile())
    # With nothing to measure, the engine must not invent a drawdown or
    # claim a recovery; it reports a flat/normal state.
    assert not dd.recovered
    assert dd.action == "normal"
    assert not dd.blocks_new_positions
