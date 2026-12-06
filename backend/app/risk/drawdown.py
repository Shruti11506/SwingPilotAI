"""Drawdown protection (section 10).

Drawdown is measured from the historical PEAK equity to current equity, using
real equity observations only. The engine never assumes a drawdown has
recovered without data, and the four risk actions - NORMAL, CAUTION,
REDUCED_RISK, TRADING_BLOCKED - come from configurable thresholds on the active
profile.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.risk.inputs import PortfolioState
from app.risk.profile import RISK_ACTIONS, RiskProfile


@dataclass
class Drawdown:
    initial_capital: Optional[float] = None
    current_equity: Optional[float] = None
    peak_equity: Optional[float] = None
    drawdown_amount: float = 0.0
    drawdown_pct: float = 0.0
    max_drawdown_pct: float = 0.0
    recovered: bool = False
    action: str = "normal"
    risk_factor: float = 1.0          # multiplier the sizing engine should apply
    blocks_new_positions: bool = False
    reason: str = ""
    data_available: bool = True
    note: str = ""


def _current_equity(portfolio: PortfolioState, profile: RiskProfile) -> Optional[float]:
    if portfolio.equity_curve:
        return portfolio.equity_curve[-1].equity
    # Fall back to capital + unrealised, when a curve was not recorded.
    unreal = portfolio.total_unrealized()
    if unreal is None:
        return None
    return round(profile.total_capital + unreal, 2)


def _peak_equity(portfolio: PortfolioState, profile: RiskProfile, current: Optional[float]) -> Optional[float]:
    candidates = [p.equity for p in portfolio.equity_curve]
    if portfolio.peak_equity is not None:
        candidates.append(portfolio.peak_equity)
    if portfolio.initial_capital is not None:
        candidates.append(portfolio.initial_capital)
    else:
        candidates.append(profile.total_capital)
    if current is not None:
        candidates.append(current)
    return max(candidates) if candidates else None


def _max_drawdown(portfolio: PortfolioState) -> float:
    """Largest peak-to-trough drop across the recorded curve, as a percentage."""
    peak = None
    worst = 0.0
    for point in portfolio.equity_curve:
        if peak is None or point.equity > peak:
            peak = point.equity
        if peak and peak > 0:
            dd = (peak - point.equity) / peak * 100.0
            worst = max(worst, dd)
    return round(worst, 3)


def evaluate_drawdown(
    portfolio: PortfolioState, profile: RiskProfile
) -> Drawdown:
    """Current drawdown and the risk action it triggers. Never assumes recovery."""
    current = _current_equity(portfolio, profile)
    out = Drawdown(
        initial_capital=portfolio.initial_capital or profile.total_capital,
        current_equity=current,
    )
    if current is None:
        out.data_available = False
        out.note = (
            "No equity observation and no unrealised P&L were available, so drawdown could "
            "not be measured. No drawdown action is applied, and recovery is not assumed."
        )
        return out

    peak = _peak_equity(portfolio, profile, current)
    out.peak_equity = peak
    if peak and peak > 0:
        out.drawdown_amount = round(max(0.0, peak - current), 2)
        out.drawdown_pct = round(out.drawdown_amount / peak * 100.0, 3)
    out.max_drawdown_pct = max(_max_drawdown(portfolio), out.drawdown_pct)
    out.recovered = out.drawdown_pct == 0.0 and bool(portfolio.equity_curve)

    dd = out.drawdown_pct
    if dd >= profile.drawdown_block_pct:
        out.action = "trading_blocked"
        out.risk_factor = 0.0
        out.blocks_new_positions = True
        out.reason = (
            f"Drawdown {dd:.1f}% has reached the {profile.drawdown_block_pct:.0f}% hard limit. "
            f"New positions are blocked until equity recovers."
        )
    elif dd >= profile.drawdown_reduced_risk_pct:
        out.action = "reduced_risk"
        out.risk_factor = profile.reduced_risk_factor
        out.reason = (
            f"Drawdown {dd:.1f}% is past the {profile.drawdown_reduced_risk_pct:.0f}% "
            f"reduced-risk threshold, so permitted per-trade risk is scaled to "
            f"{profile.reduced_risk_factor:.0%}."
        )
    elif dd >= profile.drawdown_caution_pct:
        out.action = "caution"
        out.reason = (
            f"Drawdown {dd:.1f}% is past the {profile.drawdown_caution_pct:.0f}% caution "
            f"threshold. Size is not reduced yet, but new risk should be taken carefully."
        )
    else:
        out.reason = f"Drawdown {dd:.1f}% is within normal limits."
    return out
