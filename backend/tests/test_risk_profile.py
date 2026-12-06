"""Phase 7 section 2: risk profile configuration and validation."""

from app.risk.profile import (
    PRESETS,
    RiskProfile,
    default_profile,
    preset_profile,
    validate_profile,
)


def test_the_four_presets_the_brief_names_exist():
    assert set(PRESETS) == {"conservative", "moderate", "aggressive", "custom"}


def test_presets_ascend_in_risk_appetite():
    c = preset_profile("conservative")
    m = preset_profile("moderate")
    a = preset_profile("aggressive")
    assert c.max_risk_per_trade_pct < m.max_risk_per_trade_pct < a.max_risk_per_trade_pct
    assert c.max_portfolio_risk_pct < m.max_portfolio_risk_pct < a.max_portfolio_risk_pct
    assert c.min_risk_reward > m.min_risk_reward > a.min_risk_reward


def test_derived_amounts_follow_the_percentages():
    p = RiskProfile(total_capital=100_000, max_risk_per_trade_pct=1.0, max_portfolio_risk_pct=6.0)
    assert p.max_risk_per_trade_amount == 1000.0
    assert p.max_portfolio_risk_amount == 6000.0


def test_cash_is_derived_when_not_set_and_never_negative():
    p = RiskProfile(total_capital=100_000, deployed_capital=30_000)
    assert p.cash == 70_000
    over = RiskProfile(total_capital=100_000, deployed_capital=120_000)
    assert over.cash == 0.0


def test_editing_a_preset_marks_it_custom():
    p = default_profile()
    edited = p.with_updates(max_risk_per_trade_pct=1.5)
    assert edited.preset == "custom"
    assert edited.name == "Custom"


def test_an_unchanged_update_keeps_the_preset():
    p = default_profile()
    same = p.with_updates(total_capital=50_000)  # capital is not a preset field
    assert same.preset == "moderate"


def test_a_valid_profile_passes():
    ok, errors = validate_profile(default_profile())
    assert ok and not errors


def test_a_single_trade_exceeding_portfolio_risk_is_incoherent():
    bad = RiskProfile(max_risk_per_trade_pct=10.0, max_portfolio_risk_pct=5.0)
    ok, errors = validate_profile(bad)
    assert not ok
    assert any("exceeds max portfolio risk" in e for e in errors)


def test_weekly_below_daily_loss_is_rejected():
    bad = RiskProfile(max_daily_loss_pct=5.0, max_weekly_loss_pct=3.0)
    ok, errors = validate_profile(bad)
    assert not ok
    assert any("week contains its worst day" in e for e in errors)


def test_drawdown_thresholds_must_ascend():
    bad = RiskProfile(drawdown_caution_pct=10.0, drawdown_reduced_risk_pct=5.0, drawdown_block_pct=8.0)
    ok, errors = validate_profile(bad)
    assert not ok
    assert any("ascend" in e for e in errors)


def test_negative_capital_is_rejected():
    ok, errors = validate_profile(RiskProfile(total_capital=-1))
    assert not ok


def test_the_default_is_explicitly_a_configurable_policy_not_a_rule():
    # The moderate default is sensible but modest; the UI/API label it configurable.
    p = default_profile()
    assert p.max_risk_per_trade_pct == 1.0
    assert p.preset == "moderate"
