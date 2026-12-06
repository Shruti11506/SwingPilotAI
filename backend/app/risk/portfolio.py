"""Portfolio risk, exposure and concentration (sections 5 and 6).

The portfolio engine reads existing positions and reports the aggregate risk
picture, without double-counting and without pretending a breached stop can
still be exited at the stop price.

Two distinctions the brief insists on, kept throughout:
  * ORIGINAL trade risk (entry -> stop) vs CURRENT remaining risk (mark -> stop);
  * planned loss at the stop vs GAP risk when price is already past the stop.

A long whose price sits below its stop contributes its real unrealised loss as
gap risk, not a comforting "risk at stop" of zero.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.risk.inputs import PortfolioState, Position
from app.risk.profile import RiskProfile


@dataclass
class PositionRisk:
    symbol: str
    quantity: int
    entry_price: float
    current_price: Optional[float]
    stop_loss: Optional[float]
    sector: Optional[str]
    capital_deployed: float
    market_value: float
    unrealized_pnl: Optional[float]
    original_risk: Optional[float]
    current_risk_at_stop: Optional[float]
    risk_pct_of_capital: Optional[float]
    exposure_pct: Optional[float]
    stop_breached: Optional[bool]
    gap_risk: Optional[float]
    status: str
    note: str = ""


@dataclass
class ExposureBucket:
    key: str
    capital: float
    risk: float
    exposure_pct: float
    position_count: int
    over_limit: bool = False
    limit_pct: Optional[float] = None


@dataclass
class PortfolioRisk:
    total_capital: float = 0.0
    total_market_value: float = 0.0
    total_deployed: float = 0.0
    available_cash: float = 0.0
    deployment_pct: float = 0.0
    total_exposure_pct: float = 0.0
    total_planned_risk: float = 0.0
    portfolio_risk_pct: float = 0.0
    remaining_risk_capacity: float = 0.0
    total_unrealized: Optional[float] = None
    total_gap_risk: float = 0.0
    position_count: int = 0
    positions: List[PositionRisk] = field(default_factory=list)
    stock_exposure: List[ExposureBucket] = field(default_factory=list)
    sector_exposure: List[ExposureBucket] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    breaches: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


def _position_risk(position: Position, total_capital: float) -> PositionRisk:
    original = position.original_risk()
    current = position.risk_at_stop()
    breached = position.stop_breached
    gap_risk = None
    note = ""

    if breached:
        # Do not pretend the stop still protects. Gap risk is the real open loss.
        unrl = position.unrealized_pnl
        gap_risk = abs(unrl) if unrl is not None and unrl < 0 else None
        current = 0.0 if current is None else current
        note = (
            "Price has passed the stop. The stop no longer bounds the loss; the open loss "
            "shown is live and could widen on a gap."
        )

    risk_for_pct = current if current is not None else original
    return PositionRisk(
        symbol=position.symbol,
        quantity=position.quantity,
        entry_price=position.entry_price,
        current_price=position.current_price,
        stop_loss=position.stop_loss,
        sector=position.sector,
        capital_deployed=position.capital_deployed,
        market_value=position.market_value,
        unrealized_pnl=position.unrealized_pnl,
        original_risk=original,
        current_risk_at_stop=current,
        risk_pct_of_capital=(
            round(risk_for_pct / total_capital * 100.0, 3)
            if risk_for_pct is not None and total_capital > 0 else None
        ),
        exposure_pct=(
            round(position.market_value / total_capital * 100.0, 3) if total_capital > 0 else None
        ),
        stop_breached=breached,
        gap_risk=gap_risk,
        status=position.status,
        note=note,
    )


def _buckets(
    position_risks: List[PositionRisk],
    key_fn,
    total_capital: float,
    limit_pct: float,
) -> List[ExposureBucket]:
    grouped: Dict[str, List[PositionRisk]] = {}
    for pr in position_risks:
        grouped.setdefault(key_fn(pr), []).append(pr)
    out: List[ExposureBucket] = []
    for key, items in grouped.items():
        capital = round(sum(i.capital_deployed for i in items), 2)
        risk = round(sum((i.current_risk_at_stop or 0.0) for i in items), 2)
        exposure_pct = round(capital / total_capital * 100.0, 3) if total_capital > 0 else 0.0
        out.append(ExposureBucket(
            key=key, capital=capital, risk=risk, exposure_pct=exposure_pct,
            position_count=len(items),
            over_limit=exposure_pct > limit_pct,
            limit_pct=limit_pct,
        ))
    return sorted(out, key=lambda b: b.capital, reverse=True)


def calculate_portfolio_risk(
    portfolio: PortfolioState, profile: RiskProfile
) -> PortfolioRisk:
    """The aggregate risk picture. Deterministic; never fetches, never invents."""
    total_capital = profile.total_capital
    open_positions = portfolio.open_positions
    out = PortfolioRisk(total_capital=total_capital, position_count=len(open_positions))

    position_risks = [_position_risk(p, total_capital) for p in open_positions]
    out.positions = position_risks

    out.total_deployed = round(sum(p.capital_deployed for p in position_risks), 2)
    out.total_market_value = round(sum(p.market_value for p in position_risks), 2)
    out.available_cash = round(max(0.0, total_capital - out.total_deployed), 2)
    out.deployment_pct = round(out.total_deployed / total_capital * 100.0, 3) if total_capital else 0.0
    out.total_exposure_pct = round(
        out.total_market_value / total_capital * 100.0, 3
    ) if total_capital else 0.0

    # Total planned risk = sum of current risk-at-stop, NOT double-counting the
    # gap-risk positions (their protective stop is gone, so they contribute 0 to
    # stop-based risk and their gap risk is reported separately).
    out.total_planned_risk = round(
        sum((p.current_risk_at_stop or 0.0) for p in position_risks), 2
    )
    out.total_gap_risk = round(sum((p.gap_risk or 0.0) for p in position_risks), 2)
    out.portfolio_risk_pct = round(
        out.total_planned_risk / total_capital * 100.0, 3
    ) if total_capital else 0.0
    out.remaining_risk_capacity = round(
        max(0.0, profile.max_portfolio_risk_amount - out.total_planned_risk), 2
    )

    unreal = [p.unrealized_pnl for p in position_risks if p.unrealized_pnl is not None]
    out.total_unrealized = round(sum(unreal), 2) if unreal else (0.0 if position_risks else None)

    out.stock_exposure = _buckets(
        position_risks, lambda pr: pr.symbol, total_capital, profile.max_stock_exposure_pct
    )
    out.sector_exposure = _buckets(
        position_risks, lambda pr: pr.sector or "unclassified",
        total_capital, profile.max_sector_exposure_pct,
    )

    # --- warnings and breaches ---------------------------------------------
    for pr in position_risks:
        if pr.stop_breached:
            out.breaches.append(
                f"{pr.symbol}: price {pr.current_price} is past the stop {pr.stop_loss}. "
                + pr.note
            )
    for bucket in out.stock_exposure:
        if bucket.over_limit:
            out.warnings.append(
                f"Single-stock concentration: {bucket.key} is {bucket.exposure_pct:.1f}% of "
                f"capital, above the {bucket.limit_pct:.0f}% limit."
            )
    for bucket in out.sector_exposure:
        if bucket.over_limit and bucket.key != "unclassified":
            out.warnings.append(
                f"Sector concentration: {bucket.key} is {bucket.exposure_pct:.1f}% of capital, "
                f"above the {bucket.limit_pct:.0f}% limit."
            )
        count = bucket.position_count
        if count > profile.max_positions_per_sector and bucket.key != "unclassified":
            out.warnings.append(
                f"{count} open positions in {bucket.key}, above the "
                f"{profile.max_positions_per_sector}-per-sector limit."
            )
    if out.portfolio_risk_pct > profile.max_portfolio_risk_pct:
        out.breaches.append(
            f"Portfolio planned risk is {out.portfolio_risk_pct:.2f}% of capital, above the "
            f"{profile.max_portfolio_risk_pct:.1f}% limit."
        )
    if out.deployment_pct > profile.max_capital_deployment_pct:
        out.warnings.append(
            f"Capital deployment is {out.deployment_pct:.1f}%, above the "
            f"{profile.max_capital_deployment_pct:.0f}% cap."
        )
    if len(open_positions) > profile.max_open_positions:
        out.warnings.append(
            f"{len(open_positions)} open positions, above the "
            f"{profile.max_open_positions}-position limit."
        )
    if any(p.unrealized_pnl is None for p in position_risks):
        out.notes.append(
            "Some positions have no current price, so their unrealised P&L and gap risk could "
            "not be measured. Those figures exclude them rather than assuming zero."
        )
    return out


def remaining_risk_capacity(
    portfolio: PortfolioState, profile: RiskProfile
) -> float:
    """Portfolio-risk budget still available, for the sizing engine to consume."""
    return calculate_portfolio_risk(portfolio, profile).remaining_risk_capacity


def exposure_for(
    portfolio: PortfolioState, profile: RiskProfile, symbol: str, sector: Optional[str]
) -> Dict[str, float]:
    """Existing deployed capital in one stock and one sector, for sizing."""
    risk = calculate_portfolio_risk(portfolio, profile)
    stock = next((b.capital for b in risk.stock_exposure if b.key == symbol), 0.0)
    sector_key = sector or "unclassified"
    sector_cap = next((b.capital for b in risk.sector_exposure if b.key == sector_key), 0.0)
    return {"stock": stock, "sector": sector_cap}
