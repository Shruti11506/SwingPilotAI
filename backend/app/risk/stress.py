"""Gap/slippage/execution risk and the scenario engine (sections 11 and 14).

A stop-loss order does not guarantee a fill at the stop. This module produces,
for one trade and for the whole portfolio, a set of clearly-labelled HYPOTHETICAL
stress calculations: normal execution, moderate slippage, a gap through the
stop, and a severe stress move. The adverse-move sizes are configurable and are
documented here, not pulled from thin air, and none of it is presented as a
forecast.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.risk.charges import net_risk
from app.risk.inputs import PortfolioState, Position
from app.risk.profile import RiskProfile

#: Default adverse-move assumptions beyond the stop, as % of the stop price.
#: Configurable; documented so no assumption is arbitrary.
DEFAULT_STRESS_LEVELS: Dict[str, float] = {
    "normal": 0.0,           # filled at the stop
    "moderate_slippage": 0.5,
    "gap_down": 3.0,
    "severe": 7.0,
}

SCENARIO_DISCLAIMER = (
    "Hypothetical stress calculations, not forecasts. They show what a loss WOULD be under a "
    "stated adverse move; nothing here says such a move will happen. The adverse-move sizes "
    "are configurable assumptions."
)


@dataclass
class StressOutcome:
    scenario: str
    adverse_move_pct: float
    exit_price: float
    gross_loss: float
    estimated_net_loss: float
    loss_pct_of_capital: Optional[float] = None
    note: str = ""


@dataclass
class TradeStress:
    symbol: str
    quantity: int
    entry_price: float
    stop_loss: float
    planned_risk: float = 0.0
    outcomes: List[StressOutcome] = field(default_factory=list)
    disclaimer: str = SCENARIO_DISCLAIMER


def stress_trade(
    symbol: str,
    quantity: int,
    entry_price: float,
    stop_loss: float,
    profile: RiskProfile,
    direction: str = "long",
    levels: Optional[Dict[str, float]] = None,
) -> TradeStress:
    """Loss at the stop and under adverse moves beyond it. Deterministic."""
    levels = levels or DEFAULT_STRESS_LEVELS
    out = TradeStress(symbol=symbol, quantity=quantity, entry_price=entry_price, stop_loss=stop_loss)
    if quantity <= 0 or entry_price <= 0 or stop_loss <= 0:
        return out

    planned = net_risk(
        quantity, entry_price, stop_loss, direction=direction,
        rates=profile.charge_rates, slippage_pct=profile.slippage_pct,
    )
    out.planned_risk = planned.gross_risk

    for scenario, pct in levels.items():
        if direction == "long":
            exit_price = round(stop_loss * (1 - pct / 100.0), 2)
        else:
            exit_price = round(stop_loss * (1 + pct / 100.0), 2)
        detail = net_risk(
            quantity, entry_price, exit_price, direction=direction,
            rates=profile.charge_rates, slippage_pct=profile.slippage_pct,
        )
        gross = detail.gross_risk
        out.outcomes.append(StressOutcome(
            scenario=scenario, adverse_move_pct=pct, exit_price=exit_price,
            gross_loss=gross, estimated_net_loss=detail.net_risk_at_stop,
            loss_pct_of_capital=(
                round(detail.net_risk_at_stop / profile.total_capital * 100.0, 3)
                if profile.total_capital > 0 else None
            ),
            note=(
                "Filled at the stop." if pct == 0 else
                f"Price gaps {pct:.1f}% through the stop before the exit fills."
            ),
        ))
    return out


# --------------------------------------------------------------------------- #
# Portfolio stress scenarios (section 14)
# --------------------------------------------------------------------------- #
@dataclass
class PortfolioStressScenario:
    name: str
    description: str
    total_loss: float
    loss_pct_of_capital: float
    resulting_equity: float
    affected_positions: int
    note: str = ""


@dataclass
class PortfolioStress:
    total_capital: float = 0.0
    scenarios: List[PortfolioStressScenario] = field(default_factory=list)
    disclaimer: str = SCENARIO_DISCLAIMER
    limitations: List[str] = field(default_factory=list)


def stress_portfolio(
    portfolio: PortfolioState,
    profile: RiskProfile,
    shock_pct: float = 10.0,
    sector: Optional[str] = None,
) -> PortfolioStress:
    """Adverse portfolio scenarios: all stops hit, a shock, a sector shock."""
    out = PortfolioStress(total_capital=profile.total_capital)
    positions = portfolio.open_positions
    if not positions:
        out.limitations.append("No open positions, so there is nothing to stress.")
        return out

    equity_base = profile.total_capital

    def scenario(name: str, description: str, loss: float, affected: int, note: str = "") -> None:
        loss = round(loss, 2)
        out.scenarios.append(PortfolioStressScenario(
            name=name, description=description, total_loss=loss,
            loss_pct_of_capital=round(loss / equity_base * 100.0, 3) if equity_base else 0.0,
            resulting_equity=round(equity_base - loss, 2),
            affected_positions=affected, note=note,
        ))

    # 1. All stops hit (at the stop, pre-gap).
    all_stops = sum((p.risk_at_stop() or 0.0) for p in positions)
    scenario(
        "all_stops_hit", "Every protective stop is hit at the stop price.",
        all_stops, len(positions),
        "Uses current-to-stop risk; positions already past their stop contribute their open loss.",
    )

    # 2. Every position loses `shock_pct` of its market value.
    shock_loss = sum(p.market_value * shock_pct / 100.0 for p in positions)
    scenario(
        "market_shock", f"Every position falls {shock_pct:.0f}% regardless of its stop.",
        shock_loss, len(positions),
        "A broad drawdown can exceed stop-based risk when stops gap.",
    )

    # 3. Sector shock: one sector falls `shock_pct`.
    target_sector = sector or _largest_sector(positions)
    if target_sector is not None:
        affected = [p for p in positions if (p.sector or "unclassified") == target_sector]
        sector_loss = sum(p.market_value * shock_pct / 100.0 for p in affected)
        scenario(
            "sector_shock", f"The {target_sector} sector falls {shock_pct:.0f}%.",
            sector_loss, len(affected),
        )

    # 4. Consecutive losses: the N worst stop losses all hit in a row.
    stop_losses = sorted((p.risk_at_stop() or 0.0) for p in positions)[-3:]
    scenario(
        "consecutive_losses", "The three largest stop losses are realised in succession.",
        sum(stop_losses), min(3, len(positions)),
        "Clustered losses are how a drawdown limit is actually reached.",
    )
    return out


def _largest_sector(positions: List[Position]) -> Optional[str]:
    totals: Dict[str, float] = {}
    for p in positions:
        totals[p.sector or "unclassified"] = totals.get(p.sector or "unclassified", 0.0) + p.market_value
    totals.pop("unclassified", None)
    if not totals:
        return None
    return max(totals, key=totals.get)
