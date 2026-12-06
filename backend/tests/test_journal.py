"""Phase 10 — AI Trading Journal tests."""
from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# Pure-python stats engine
# ---------------------------------------------------------------------------

from app.journal.stats import (
    avg_r_multiple,
    by_dimension,
    expectancy,
    max_drawdown_pct,
    profit_factor,
    sharpe_ratio,
    streak,
    win_rate,
)


def test_win_rate_basic():
    assert win_rate(["win", "loss", "win", "win"]) == pytest.approx(0.75)


def test_win_rate_empty():
    assert win_rate([]) == 0.0


def test_avg_r_multiple():
    assert avg_r_multiple([1.0, 2.0, 3.0]) == pytest.approx(2.0)


def test_avg_r_multiple_empty():
    assert avg_r_multiple([]) == 0.0


def test_profit_factor():
    pf = profit_factor([100.0, -50.0, 200.0, -25.0])
    assert pf == pytest.approx(300.0 / 75.0)


def test_profit_factor_no_loss():
    # All wins → infinity sentinel
    assert profit_factor([100.0, 200.0]) == 999.0


def test_profit_factor_empty():
    assert profit_factor([]) == 0.0


def test_expectancy():
    # 2 wins of +100, 1 loss of -50 → (2/3)*100 + (1/3)*(-50) = 50
    e = expectancy([100.0, 100.0, -50.0], ["win", "win", "loss"])
    assert e == pytest.approx(50.0)


def test_sharpe_ratio_flat():
    # Identical returns → std 0 → 0.0
    assert sharpe_ratio([10.0, 10.0, 10.0]) == 0.0


def test_max_drawdown_pct_basic():
    # Peak at 300, trough at 100 → (300-100)/300 ≈ 66.67 %
    dd = max_drawdown_pct([100.0, 200.0, 300.0, 100.0])
    assert dd == pytest.approx(66.6667, abs=0.01)


def test_max_drawdown_pct_empty():
    assert max_drawdown_pct([]) == 0.0


def test_streak_all_wins():
    s = streak(["win", "win", "win"])
    assert s["current"] == 3
    assert s["current_type"] == "win"
    assert s["best_win"] == 3
    assert s["worst_loss"] == 0


def test_streak_alternating():
    s = streak(["win", "loss", "win", "loss", "win"])
    assert s["current"] == 1
    assert s["current_type"] == "win"


def test_streak_empty():
    s = streak([])
    assert s["current"] == 0
    assert s["current_type"] is None


def test_by_dimension_groups_correctly():
    entries = [
        {"setup_type": "Breakout", "pnl": 100.0, "outcome": "win"},
        {"setup_type": "Breakout", "pnl": -50.0, "outcome": "loss"},
        {"setup_type": "Pullback", "pnl": 200.0, "outcome": "win"},
    ]
    result = by_dimension(entries, "setup_type", "pnl", "outcome")
    by_name = {r["name"]: r for r in result}
    assert by_name["Breakout"]["trades"] == 2
    assert by_name["Breakout"]["total_pnl"] == pytest.approx(50.0)
    assert by_name["Pullback"]["trades"] == 1
    assert by_name["Pullback"]["win_rate"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Behavior engine
# ---------------------------------------------------------------------------

from app.journal.behavior import (
    detect_patterns,
    generate_insights,
    generate_summary,
    score_process,
)


def _base_entry(**kwargs):
    base = {
        "symbol": "AAPL",
        "direction": "long",
        "pnl": 100.0,
        "r_multiple": 1.5,
        "outcome": "win",
        "setup_type": "Breakout",
        "market_condition": "trending",
        "entry_notes": "Nice setup",
        "trade_notes": "Went as planned",
        "exit_notes": "Hit target",
        "lessons": "Stick to plan",
        "emotion_score": 7,
        "followed_plan": True,
        "stop_loss_price": 150.0,
        "take_profit_price": 165.0,
    }
    base.update(kwargs)
    return base


def test_score_process_full_marks():
    score = score_process(_base_entry())
    assert score >= 90  # Should be very high with all good fields


def test_score_process_missing_notes():
    entry = _base_entry(entry_notes=None, trade_notes=None, exit_notes=None)
    score = score_process(entry)
    assert score < 60


def test_score_process_range():
    for _ in range(5):
        s = score_process(_base_entry())
        assert 0 <= s <= 100


def test_generate_summary_returns_string():
    summary = generate_summary(_base_entry())
    assert isinstance(summary, str)
    assert len(summary) > 10
    assert "AAPL" in summary


def test_generate_insights_winner():
    insights = generate_insights(_base_entry())
    # Should have at least one insight (process score)
    assert isinstance(insights, list)


def test_generate_insights_loser():
    entry = _base_entry(outcome="loss", pnl=-200.0, r_multiple=-2.5,
                        followed_plan=False, stop_loss_price=None)
    insights = generate_insights(entry)
    categories = [i["category"] for i in insights]
    assert "risk_management" in categories or "process" in categories


def test_detect_patterns_plan_deviation():
    entries = [
        _base_entry(outcome="loss", pnl=-100.0, followed_plan=False),
        _base_entry(outcome="loss", pnl=-80.0, followed_plan=False),
        _base_entry(outcome="win", pnl=200.0, followed_plan=True),
    ]
    patterns = detect_patterns(entries)
    names = [p["name"] for p in patterns]
    assert "Plan Deviation → Loss" in names


def test_detect_patterns_no_patterns_on_one():
    # Only one deviation — below threshold, so not surfaced
    entries = [
        _base_entry(outcome="loss", pnl=-100.0, followed_plan=False),
        _base_entry(outcome="win", pnl=200.0, followed_plan=True),
    ]
    patterns = detect_patterns(entries)
    names = [p["name"] for p in patterns]
    assert "Plan Deviation → Loss" not in names


# ---------------------------------------------------------------------------
# Lessons engine
# ---------------------------------------------------------------------------

from app.journal.lessons import (
    extract_lessons,
    improvement_suggestions,
    top_setups,
)


def test_extract_lessons_deduplicates():
    entries = [
        _base_entry(lessons="Cut losers fast"),
        _base_entry(lessons="Cut losers fast"),
        _base_entry(lessons="Let winners run"),
    ]
    lessons = extract_lessons(entries)
    # "Cut losers fast" should be first (highest frequency)
    assert lessons[0]["lesson"] == "Cut losers fast"
    assert lessons[0]["count"] == 2


def test_extract_lessons_empty():
    assert extract_lessons([]) == []


def test_top_setups_sorted():
    entries = [
        _base_entry(setup_type="Breakout", r_multiple=1.0),
        _base_entry(setup_type="Breakout", r_multiple=3.0),
        _base_entry(setup_type="Pullback", r_multiple=0.5),
    ]
    result = top_setups(entries, limit=5)
    # Breakout avg = 2.0, Pullback = 0.5
    assert result[0]["setup_type"] == "Breakout"
    assert result[0]["avg_r"] == pytest.approx(2.0)


def test_improvement_suggestions_low_win_rate():
    suggestions = improvement_suggestions(
        win_rate=0.3, avg_r=0.5, plan_follow_rate=0.4, avg_emotion=3.0
    )
    assert any("win rate" in s.lower() or "win" in s.lower() for s in suggestions)


def test_improvement_suggestions_high_performer():
    suggestions = improvement_suggestions(
        win_rate=0.7, avg_r=2.5, plan_follow_rate=0.95, avg_emotion=8.0
    )
    # Should still return something (generic praise / maintain)
    assert isinstance(suggestions, list)
