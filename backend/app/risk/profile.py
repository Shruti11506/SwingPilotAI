"""User risk profile and configuration (section 2).

A risk profile is a set of CONFIGURABLE POLICIES, not universal financial truth.
The defaults below are deliberately conservative starting points - a 1% risk per
trade, a 6% portfolio risk ceiling - but every one of them is a choice the user
can change, and nothing in this engine treats a default as "correct". The docs
and the API both say so.

Everything here is a plain dataclass with no database and no pydantic, so the
whole risk engine can be exercised in isolation. Persistence is a separate,
thin layer (app.models.risk) that stores and reloads these values.
"""

from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Tuple

#: The named presets the brief asks for. CUSTOM is any profile the user has
#: edited away from a preset.
PRESETS = ("conservative", "moderate", "aggressive", "custom")

#: Risk actions a drawdown or loss-limit policy can demand. Ordered by severity.
RISK_ACTIONS = ("normal", "caution", "reduced_risk", "trading_blocked")


@dataclass
class RiskProfile:
    """One user's configurable risk policy. Every field is a policy, not a law."""

    name: str = "Moderate"
    preset: str = "moderate"

    # -- capital ------------------------------------------------------------
    total_capital: float = 100_000.0
    deployed_capital: float = 0.0
    available_cash: Optional[float] = None       # None -> total - deployed

    # -- per-trade risk -----------------------------------------------------
    max_risk_per_trade_pct: float = 1.0          # % of total capital
    min_risk_reward: float = 1.5

    # -- portfolio risk -----------------------------------------------------
    max_portfolio_risk_pct: float = 6.0          # % of total capital at risk at once
    max_capital_deployment_pct: float = 80.0     # % of total capital deployable
    max_open_positions: int = 8
    max_positions_per_sector: int = 3

    # -- concentration ------------------------------------------------------
    max_stock_exposure_pct: float = 20.0         # % of total capital in one stock
    max_sector_exposure_pct: float = 35.0        # % of total capital in one sector
    max_correlated_group_exposure_pct: float = 40.0
    restrict_correlated_exposure: bool = True

    # -- loss limits --------------------------------------------------------
    max_daily_loss_pct: float = 3.0              # % of total capital
    max_weekly_loss_pct: float = 6.0
    max_drawdown_pct: float = 15.0
    include_unrealized_in_loss_limits: bool = False

    # -- drawdown policy ----------------------------------------------------
    drawdown_caution_pct: float = 5.0
    drawdown_reduced_risk_pct: float = 10.0
    drawdown_block_pct: float = 15.0
    #: When REDUCED_RISK is active, scale per-trade risk by this factor.
    reduced_risk_factor: float = 0.5

    # -- consecutive losses (optional) --------------------------------------
    reduce_risk_after_consecutive_losses: Optional[int] = None
    consecutive_loss_risk_factor: float = 0.5

    # -- execution assumptions ---------------------------------------------
    slippage_pct: float = 0.05                   # per side, % of price
    charge_rates: Dict[str, float] = field(default_factory=dict)  # overrides Phase 6 defaults

    # -- liquidity ----------------------------------------------------------
    min_avg_traded_value: float = 20_000_000.0   # Rs 2 crore/day
    max_position_vs_adv_pct: float = 10.0        # position <= this % of 1-day traded value

    # -- event risk ---------------------------------------------------------
    #: Within this many days of a high-impact event, scale permitted size.
    event_risk_days: int = 3
    event_risk_size_factor: float = 0.0          # 0 -> reject; 0.5 -> halve

    # -- horizon ------------------------------------------------------------
    horizon: str = "2w"
    prohibit_averaging_down: bool = True

    @property
    def cash(self) -> float:
        """Available cash, derived when not set explicitly, never negative."""
        if self.available_cash is not None:
            return max(0.0, self.available_cash)
        return max(0.0, self.total_capital - self.deployed_capital)

    @property
    def max_risk_per_trade_amount(self) -> float:
        return round(self.total_capital * self.max_risk_per_trade_pct / 100.0, 2)

    @property
    def max_portfolio_risk_amount(self) -> float:
        return round(self.total_capital * self.max_portfolio_risk_pct / 100.0, 2)

    @property
    def max_deployable_amount(self) -> float:
        return round(self.total_capital * self.max_capital_deployment_pct / 100.0, 2)

    @property
    def max_daily_loss_amount(self) -> float:
        return round(self.total_capital * self.max_daily_loss_pct / 100.0, 2)

    @property
    def max_weekly_loss_amount(self) -> float:
        return round(self.total_capital * self.max_weekly_loss_pct / 100.0, 2)

    @property
    def max_stock_exposure_amount(self) -> float:
        return round(self.total_capital * self.max_stock_exposure_pct / 100.0, 2)

    @property
    def max_sector_exposure_amount(self) -> float:
        return round(self.total_capital * self.max_sector_exposure_pct / 100.0, 2)

    def with_updates(self, **changes) -> "RiskProfile":
        """A copy with changes applied, marked CUSTOM if it leaves its preset."""
        updated = replace(self, **changes)
        base = preset_profile(self.preset)
        if updated.preset == self.preset and not _matches_preset(updated, base):
            updated.preset = "custom"
            if updated.name == base.name:
                updated.name = "Custom"
        return updated


#: Preset parameter sets. Every value is a policy choice, documented as such.
_PRESET_PARAMS: Dict[str, Dict[str, object]] = {
    "conservative": dict(
        name="Conservative", preset="conservative",
        max_risk_per_trade_pct=0.5, min_risk_reward=2.0,
        max_portfolio_risk_pct=3.0, max_capital_deployment_pct=50.0,
        max_open_positions=5, max_positions_per_sector=2,
        max_stock_exposure_pct=12.0, max_sector_exposure_pct=25.0,
        max_correlated_group_exposure_pct=25.0,
        max_daily_loss_pct=2.0, max_weekly_loss_pct=4.0, max_drawdown_pct=10.0,
        drawdown_caution_pct=3.0, drawdown_reduced_risk_pct=6.0, drawdown_block_pct=10.0,
        event_risk_size_factor=0.0,
    ),
    "moderate": dict(name="Moderate", preset="moderate"),  # the dataclass defaults
    "aggressive": dict(
        name="Aggressive", preset="aggressive",
        max_risk_per_trade_pct=2.0, min_risk_reward=1.2,
        max_portfolio_risk_pct=10.0, max_capital_deployment_pct=95.0,
        max_open_positions=12, max_positions_per_sector=5,
        max_stock_exposure_pct=30.0, max_sector_exposure_pct=50.0,
        max_correlated_group_exposure_pct=55.0, restrict_correlated_exposure=False,
        max_daily_loss_pct=5.0, max_weekly_loss_pct=10.0, max_drawdown_pct=22.0,
        drawdown_caution_pct=8.0, drawdown_reduced_risk_pct=15.0, drawdown_block_pct=22.0,
        reduced_risk_factor=0.7, event_risk_size_factor=0.5,
    ),
}

#: Fields a preset defines; the rest (capital, positions, overrides) are the
#: user's and are not compared when deciding whether a profile is still a preset.
_PRESET_FIELDS = (
    "max_risk_per_trade_pct", "min_risk_reward", "max_portfolio_risk_pct",
    "max_capital_deployment_pct", "max_open_positions", "max_positions_per_sector",
    "max_stock_exposure_pct", "max_sector_exposure_pct",
    "max_correlated_group_exposure_pct", "restrict_correlated_exposure",
    "max_daily_loss_pct", "max_weekly_loss_pct", "max_drawdown_pct",
    "drawdown_caution_pct", "drawdown_reduced_risk_pct", "drawdown_block_pct",
    "event_risk_size_factor",
)


def preset_profile(preset: str) -> RiskProfile:
    """A fresh profile for a named preset. 'custom' falls back to moderate."""
    params = _PRESET_PARAMS.get(preset)
    if params is None:
        params = _PRESET_PARAMS["moderate"]
    return RiskProfile(**params)  # type: ignore[arg-type]


def _matches_preset(profile: RiskProfile, base: RiskProfile) -> bool:
    return all(getattr(profile, f) == getattr(base, f) for f in _PRESET_FIELDS)


def default_profile() -> RiskProfile:
    return preset_profile("moderate")


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate_profile(profile: RiskProfile) -> Tuple[bool, List[str]]:
    """Check a profile for incoherent policy. Returns (ok, [reasons])."""
    errors: List[str] = []

    if profile.total_capital <= 0:
        errors.append("Total capital must be positive.")
    if profile.deployed_capital < 0:
        errors.append("Deployed capital cannot be negative.")
    if profile.deployed_capital > profile.total_capital:
        errors.append("Deployed capital exceeds total capital.")

    for label, value in (
        ("max risk per trade", profile.max_risk_per_trade_pct),
        ("max portfolio risk", profile.max_portfolio_risk_pct),
        ("max capital deployment", profile.max_capital_deployment_pct),
        ("max stock exposure", profile.max_stock_exposure_pct),
        ("max sector exposure", profile.max_sector_exposure_pct),
        ("max daily loss", profile.max_daily_loss_pct),
        ("max weekly loss", profile.max_weekly_loss_pct),
        ("max drawdown", profile.max_drawdown_pct),
    ):
        if value <= 0:
            errors.append(f"{label.capitalize()} must be positive.")
        elif value > 100:
            errors.append(f"{label.capitalize()} above 100% of capital is not a meaningful limit.")

    if profile.min_risk_reward <= 0:
        errors.append("Minimum risk/reward must be positive.")
    if profile.max_open_positions < 1:
        errors.append("Maximum open positions must be at least one.")

    # Coherence, not just bounds.
    if profile.max_risk_per_trade_pct > profile.max_portfolio_risk_pct:
        errors.append(
            "Max risk per trade exceeds max portfolio risk, so a single trade could "
            "breach the portfolio limit on its own."
        )
    if profile.max_weekly_loss_pct < profile.max_daily_loss_pct:
        errors.append(
            "Max weekly loss is below max daily loss, which is incoherent - a week "
            "contains its worst day."
        )
    if not (
        profile.drawdown_caution_pct
        <= profile.drawdown_reduced_risk_pct
        <= profile.drawdown_block_pct
    ):
        errors.append(
            "Drawdown thresholds must ascend: caution <= reduced-risk <= block."
        )
    if not 0.0 <= profile.event_risk_size_factor <= 1.0:
        errors.append("Event-risk size factor must be between 0 (reject) and 1 (no change).")
    if not 0.0 < profile.reduced_risk_factor <= 1.0:
        errors.append("Reduced-risk factor must be between 0 and 1.")

    return (not errors), errors
