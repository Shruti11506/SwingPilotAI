"""Risk management service (sections 2, 15, 16 and 18).

Wires the pure-Python risk engines (app.risk) to persistence and to Phase 6.
Persistence is best-effort, exactly like the scanner: the risk engines run from
whatever is in memory, and if the database is absent the service falls back to
the default profile and an empty portfolio, saying so, rather than failing.

The engines never import this module or the ORM - the dependency is one way -
so the risk arithmetic stays fully testable without a database.
"""

from dataclasses import asdict, fields
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.logging import get_logger
from app.risk.allocation import CapitalAllocation, allocate_capital
from app.risk.assessment import RiskAssessment, evaluate_trade_risk
from app.risk.drawdown import Drawdown, evaluate_drawdown
from app.risk.inputs import (
    ClosedTrade,
    EquityPoint,
    EventInfo,
    LiquidityInfo,
    PortfolioState,
    Position,
    TradeProposal,
)
from app.risk.limits import LossLimit, evaluate_loss_limits
from app.risk.portfolio import PortfolioRisk, calculate_portfolio_risk, exposure_for
from app.risk.profile import (
    RiskProfile,
    default_profile,
    preset_profile,
    validate_profile,
)
from app.risk.sizing import PositionSizing, calculate_position_size
from app.risk.stress import PortfolioStress, stress_portfolio

logger = get_logger(__name__)

#: Fields on RiskProfile that are plain scalars we persist as JSON.
_PROFILE_FIELDS = tuple(f.name for f in fields(RiskProfile))


def profile_to_config(profile: RiskProfile) -> Dict:
    """A JSON-safe dict of the whole policy, for storage."""
    return {name: getattr(profile, name) for name in _PROFILE_FIELDS}


def config_to_profile(config: Dict) -> RiskProfile:
    """Rebuild a profile from stored config, ignoring unknown keys."""
    known = {k: v for k, v in config.items() if k in _PROFILE_FIELDS}
    return RiskProfile(**known)


class RiskService:
    """Loads profile and portfolio, runs the engines, persists best-effort."""

    def __init__(self, decision_service=None) -> None:
        # Imported lazily so the risk engines can be used without Phase 6.
        self._decision_service = decision_service

    # -- database plumbing (best-effort) ------------------------------------
    def _session_factory(self):
        try:
            from app.db.session import get_session_factory

            return get_session_factory()
        except Exception as exc:  # noqa: BLE001 - absent DB is a normal state
            logger.debug("Risk persistence unavailable: %s", exc)
            return None

    # -- risk profile (section 2) -------------------------------------------
    def get_profile(self) -> Tuple[RiskProfile, bool]:
        """Active profile and whether it came from persistent storage."""
        factory = self._session_factory()
        if factory is None:
            return default_profile(), False
        try:
            from sqlalchemy import select

            from app.models.risk import RiskProfileRecord

            with factory() as session:
                row = session.execute(
                    select(RiskProfileRecord).where(RiskProfileRecord.is_active.is_(True))
                ).scalar_one_or_none()
                if row is None:
                    return default_profile(), False
                return config_to_profile(row.config), True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load risk profile: %s", exc)
            return default_profile(), False

    def update_profile(self, changes: Dict) -> Tuple[RiskProfile, bool, List[str]]:
        """Apply a partial update, validate, and persist if a database exists."""
        current, _ = self.get_profile()
        preset = changes.pop("preset", None)
        if preset is not None and preset != "custom":
            current = preset_profile(preset)
        updated = current.with_updates(**{k: v for k, v in changes.items() if v is not None})
        ok, errors = validate_profile(updated)
        if not ok:
            return current, False, errors

        factory = self._session_factory()
        persisted = False
        if factory is not None:
            try:
                from sqlalchemy import select, update as sa_update

                from app.models.risk import RiskProfileRecord

                with factory() as session:
                    session.execute(
                        sa_update(RiskProfileRecord).values(is_active=False)
                    )
                    existing = session.execute(
                        select(RiskProfileRecord).where(RiskProfileRecord.name == updated.name)
                    ).scalar_one_or_none()
                    config = profile_to_config(updated)
                    if existing is None:
                        session.add(RiskProfileRecord(
                            name=updated.name, preset=updated.preset,
                            is_active=True, config=config,
                        ))
                    else:
                        existing.preset = updated.preset
                        existing.is_active = True
                        existing.config = config
                    session.commit()
                    persisted = True
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not persist risk profile: %s", exc)
        return updated, persisted, []

    # -- portfolio state (section 5) ----------------------------------------
    def get_portfolio_state(self, today: Optional[date] = None) -> PortfolioState:
        """Positions, closed trades and equity from the DB, or empty if absent."""
        today = today or datetime.now(timezone.utc).date()
        factory = self._session_factory()
        if factory is None:
            return PortfolioState(as_of=today)
        try:
            from sqlalchemy import select

            from app.models.risk import (
                ClosedTradeRecord,
                EquitySnapshot,
                PortfolioPosition,
            )

            with factory() as session:
                positions = [
                    Position(
                        symbol=p.symbol, quantity=p.quantity, entry_price=p.entry_price,
                        stop_loss=p.stop_loss, target1=p.target1, target2=p.target2,
                        current_price=p.current_price, sector=p.sector,
                        direction=p.direction, status=p.status, opened_at=p.opened_at,
                    )
                    for p in session.execute(select(PortfolioPosition)).scalars()
                ]
                trades = [
                    ClosedTrade(
                        symbol=t.symbol, realized_pnl=t.realized_pnl,
                        closed_at=t.closed_at, sector=t.sector,
                    )
                    for t in session.execute(select(ClosedTradeRecord)).scalars()
                ]
                equity = [
                    EquityPoint(at=e.at, equity=e.equity)
                    for e in session.execute(
                        select(EquitySnapshot).order_by(EquitySnapshot.at)
                    ).scalars()
                ]
                return PortfolioState(
                    positions=positions, closed_trades=trades, equity_curve=equity,
                    as_of=today,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load portfolio state: %s", exc)
            return PortfolioState(as_of=today)

    # -- proposal construction ----------------------------------------------
    def proposal_from_plan(self, symbol: str, refresh: bool = False) -> Optional[TradeProposal]:
        """Build a proposal from a Phase 6 trade plan, if Phase 6 is available."""
        if self._decision_service is None:
            from app.services.decision_service import DecisionService

            self._decision_service = DecisionService()
        plan = self._decision_service.generate_trade_plan(symbol, refresh=refresh)
        if plan.entry_zone_low is None or plan.stop_loss is None:
            return None
        entry = (
            round((plan.entry_zone_low + plan.entry_zone_high) / 2.0, 2)
            if plan.entry_zone_high is not None else plan.entry_zone_low
        )
        return TradeProposal(
            symbol=plan.symbol, entry_price=entry, stop_loss=plan.stop_loss,
            target1=plan.target1, target2=plan.target2, sector=plan.sector,
            decision=plan.decision, opportunity_score=plan.opportunity_score,
            risk_reward=plan.risk_reward, name=plan.name,
        )

    # -- the engines, service-wrapped ---------------------------------------
    def portfolio_risk(self, profile: Optional[RiskProfile] = None) -> PortfolioRisk:
        profile = profile or self.get_profile()[0]
        return calculate_portfolio_risk(self.get_portfolio_state(), profile)

    def size_position(
        self, proposal: TradeProposal, profile: Optional[RiskProfile] = None
    ) -> PositionSizing:
        profile = profile or self.get_profile()[0]
        portfolio = self.get_portfolio_state()
        exposure = exposure_for(portfolio, profile, proposal.symbol, proposal.sector)
        from app.risk.portfolio import remaining_risk_capacity

        return calculate_position_size(
            proposal, profile, portfolio=portfolio,
            existing_sector_exposure=exposure["sector"],
            existing_stock_exposure=exposure["stock"],
            remaining_portfolio_risk=remaining_risk_capacity(portfolio, profile),
        )

    def assess_trade(
        self,
        proposal: TradeProposal,
        profile: Optional[RiskProfile] = None,
        returns: Optional[Dict[str, Sequence[float]]] = None,
        today: Optional[date] = None,
    ) -> RiskAssessment:
        profile = profile or self.get_profile()[0]
        portfolio = self.get_portfolio_state(today)
        assessment = evaluate_trade_risk(
            proposal, profile, portfolio=portfolio, returns=returns, today=today
        )
        self._record_assessment(assessment)
        return assessment

    def loss_limits(
        self, profile: Optional[RiskProfile] = None, today: Optional[date] = None
    ) -> List[LossLimit]:
        profile = profile or self.get_profile()[0]
        return evaluate_loss_limits(self.get_portfolio_state(today), profile, today=today)

    def drawdown(self, profile: Optional[RiskProfile] = None) -> Drawdown:
        profile = profile or self.get_profile()[0]
        return evaluate_drawdown(self.get_portfolio_state(), profile)

    def allocate(
        self, proposals: List[TradeProposal], profile: Optional[RiskProfile] = None
    ) -> CapitalAllocation:
        profile = profile or self.get_profile()[0]
        return allocate_capital(proposals, profile, portfolio=self.get_portfolio_state())

    def portfolio_stress(
        self, profile: Optional[RiskProfile] = None, shock_pct: float = 10.0,
        sector: Optional[str] = None,
    ) -> PortfolioStress:
        profile = profile or self.get_profile()[0]
        return stress_portfolio(self.get_portfolio_state(), profile, shock_pct, sector)

    # -- persistence of assessments (append-only, best-effort) --------------
    def _record_assessment(self, assessment: RiskAssessment) -> None:
        factory = self._session_factory()
        if factory is None:
            return
        try:
            from app.models.risk import RiskAssessmentRecord

            with factory() as session:
                session.add(RiskAssessmentRecord(
                    symbol=assessment.symbol, verdict=assessment.verdict,
                    approved_quantity=assessment.approved_quantity,
                    planned_risk=assessment.planned_risk,
                    limiting_constraint=assessment.limiting_constraint,
                    detail={
                        "explanation": assessment.explanation,
                        "blocking_reasons": assessment.blocking_reasons,
                        "warnings": assessment.warnings,
                    },
                ))
                session.commit()
        except Exception as exc:  # noqa: BLE001
            logger.debug("Could not record assessment: %s", exc)

    @property
    def persistence_available(self) -> bool:
        return self._session_factory() is not None
