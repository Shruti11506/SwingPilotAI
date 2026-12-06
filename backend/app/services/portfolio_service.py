"""Portfolio & trade management service (sections 2-17).

Wires the pure engine (app.portfolio) to persistence (portfolio_store), to live
prices (the existing YahooProvider) and to the Phase 7 risk engine. Persistence
is best-effort: a database is used when configured, otherwise a process-local
MemoryStore keeps state for the session and the service says so. The engine
never imports this module; the dependency runs one way, so the accounting stays
testable without a database.

Mutations are append-only and idempotent. A new MANUAL trade records what the
user actually did (with the risk verdict attached as information); ADDING to a
position must pass the Phase 7 risk engine, and overselling, duplicates, invalid
prices and closed-position edits are refused by the engine's own guards.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.logging import get_logger
from app.portfolio.accounting import CapitalAccount, capital_account
from app.portfolio.analytics import Performance, performance
from app.portfolio.charges import entry_charges, exit_charges
from app.portfolio.context import PortfolioContext, build_context
from app.portfolio.errors import PortfolioError
from app.portfolio.lifecycle import ACTIVE, CLOSED, PLANNED, TERMINAL
from app.portfolio.money import D, ZERO, money, price
from app.portfolio.operations import apply_entry, record_exit
from app.portfolio.position import EntryFill, TradePosition
from app.portfolio.reconciliation import Reconciliation, reconcile
from app.portfolio.valuation import Quote, mark_positions, valuation_view
from app.services.portfolio_store import Aggregate, MemoryStore

logger = get_logger(__name__)

#: One shared in-memory store when there is no database, so state survives
#: across requests within a running backend (clearly ephemeral; lost on restart).
_MEMORY_SINGLETON: Optional[MemoryStore] = None

#: A quote older than this many days (or from a closed session) is flagged stale.
STALE_AFTER_DAYS = 4


def _new_key(prefix: str) -> str:
    return f"{prefix}:{uuid.uuid4().hex[:16]}"


class PortfolioService:
    def __init__(self, store=None, decision_service=None, risk_service=None, provider=None) -> None:
        self._store = store or self._default_store()
        self._decision_service = decision_service
        self._risk_service = risk_service
        self._provider = provider

    # -- store selection ----------------------------------------------------
    def _default_store(self):
        try:
            from app.db.session import get_session_factory

            if self._db_configured():
                from app.services.portfolio_store import SqlStore

                return SqlStore(get_session_factory())
        except Exception as exc:  # noqa: BLE001
            logger.warning("Portfolio persistence unavailable, using memory store: %s", exc)
        global _MEMORY_SINGLETON
        if _MEMORY_SINGLETON is None:
            _MEMORY_SINGLETON = MemoryStore()
        return _MEMORY_SINGLETON

    @staticmethod
    def _db_configured() -> bool:
        try:
            from app.core.config import settings

            return bool(getattr(settings, "database_configured", False))
        except Exception:  # noqa: BLE001
            return False

    @property
    def persistence_available(self) -> bool:
        return getattr(self._store, "persistent", False)

    @property
    def store(self):
        return self._store

    # -- prices -------------------------------------------------------------
    def _provider_obj(self):
        if self._provider is None:
            from app.data.yahoo import YahooProvider

            self._provider = YahooProvider()
        return self._provider

    def quotes_for(self, symbols: Sequence[str], today: Optional[date] = None) -> Dict[str, Quote]:
        """Live marks from the existing provider, with honest staleness. Never
        invents a price: a symbol that cannot be fetched gets an unavailable Quote."""
        out: Dict[str, Quote] = {}
        symbols = [s for s in dict.fromkeys(symbols) if s]
        if not symbols:
            return out
        today = today or datetime.now(timezone.utc).date()
        try:
            series_map, _status = self._provider_obj().fetch_many(list(symbols), period="1mo")
        except Exception as exc:  # noqa: BLE001
            reason = f"price provider unavailable: {exc}"
            return {s: Quote(symbol=s, available=False, reason=reason) for s in symbols}
        for s in symbols:
            series = series_map.get(s)
            latest = series.latest if series else None
            if latest is None:
                out[s] = Quote(symbol=s, available=False,
                               reason="no price returned for this symbol")
                continue
            age = series.age_days(today)
            stale = series.delayed or (age is not None and age > STALE_AFTER_DAYS)
            out[s] = Quote(
                symbol=s, price=money(latest.close),
                as_of=datetime(latest.day.year, latest.day.month, latest.day.day),
                source=series.source, stale=stale, available=True,
                reason=("end-of-day/last close; market data is delayed" if stale else ""),
            )
        return out

    # -- loading ------------------------------------------------------------
    def _load(self) -> Aggregate:
        return self._store.load()

    def _mark(self, positions: List[TradePosition], today: Optional[date] = None) -> None:
        active = [p for p in positions if p.status in ACTIVE and p.remaining_quantity > 0]
        if not active:
            return
        quotes = self.quotes_for([p.symbol for p in active], today=today)
        mark_positions(active, quotes)

    def _split(self, agg: Aggregate) -> Tuple[List[TradePosition], List[TradePosition]]:
        allpos = list(agg.positions.values())
        openp = [p for p in allpos if p.status in ACTIVE and p.remaining_quantity > 0]
        closed = [p for p in allpos if p.status in TERMINAL]
        return openp, closed

    # -- overview / capital -------------------------------------------------
    def overview(self, today: Optional[date] = None) -> dict:
        agg = self._load()
        allpos = list(agg.positions.values())
        openp, closed = self._split(agg)
        self._mark(openp, today=today)
        acct = capital_account(agg.ledger, openp, all_positions_for_realized=allpos)
        perf = performance(allpos, as_of=today)
        return {
            "persistence_available": self.persistence_available,
            "account": acct,
            "open_positions": openp,
            "closed_count": len(closed),
            "open_count": len(openp),
            "performance": perf,
            "note": (
                "" if self.persistence_available else
                "No database configured: portfolio state is kept in memory for this "
                "backend session only and is lost on restart."
            ),
        }

    def capital_summary(self, today: Optional[date] = None) -> CapitalAccount:
        agg = self._load()
        allpos = list(agg.positions.values())
        openp, _ = self._split(agg)
        self._mark(openp, today=today)
        return capital_account(agg.ledger, openp, all_positions_for_realized=allpos)

    def ledger(self, limit: int = 100, offset: int = 0) -> Tuple[list, int]:
        agg = self._load()
        entries = sorted(agg.ledger, key=lambda e: e.at, reverse=True)
        return entries[offset:offset + limit], len(entries)

    # -- cash ---------------------------------------------------------------
    def deposit(self, amount, at: Optional[datetime] = None, note: str = "",
                key: Optional[str] = None) -> CapitalAccount:
        from app.portfolio.ledger import DEPOSIT, LedgerEntry

        amt = money(amount)
        if amt <= ZERO:
            raise PortfolioError("deposit amount must be positive")
        at = at or datetime.now(timezone.utc)
        entry = LedgerEntry(DEPOSIT, amt, at, idempotency_key=key or _new_key("dep"),
                            reason="capital deposit", note=note)
        self._store.append_cash([entry])
        return self.capital_summary()

    def withdraw(self, amount, at: Optional[datetime] = None, note: str = "",
                 key: Optional[str] = None) -> CapitalAccount:
        from app.portfolio.ledger import WITHDRAWAL, LedgerEntry

        amt = money(amount)
        if amt <= ZERO:
            raise PortfolioError("withdrawal amount must be positive")
        summary = self.capital_summary()
        if amt > summary.available_cash:
            raise PortfolioError(
                f"cannot withdraw {amt}; available cash is {summary.available_cash}")
        at = at or datetime.now(timezone.utc)
        entry = LedgerEntry(WITHDRAWAL, amt, at, idempotency_key=key or _new_key("wdr"),
                            reason="capital withdrawal", note=note)
        self._store.append_cash([entry])
        return self.capital_summary()

    # -- risk bridge --------------------------------------------------------
    def to_risk_portfolio(self, today: Optional[date] = None):
        """Build a Phase 7 PortfolioState from the live Phase 8 positions."""
        from app.risk.inputs import Position as RiskPosition
        from app.risk.inputs import PortfolioState

        agg = self._load()
        openp, _ = self._split(agg)
        self._mark(openp, today=today)
        rpos = [
            RiskPosition(
                symbol=p.symbol, quantity=p.remaining_quantity,
                entry_price=float(p.average_entry_price or ZERO),
                stop_loss=float(p.stop_loss) if p.stop_loss is not None else None,
                target1=float(p.target1) if p.target1 is not None else None,
                target2=float(p.target2) if p.target2 is not None else None,
                current_price=float(p.current_price) if p.current_price is not None else None,
                sector=p.sector, direction=p.direction, status="open",
                opened_at=p.opened_at.date() if p.opened_at else None,
            )
            for p in openp
        ]
        return PortfolioState(positions=rpos, as_of=today or datetime.now(timezone.utc).date())

    def _risk_service_obj(self):
        if self._risk_service is None:
            from app.services.risk_service import RiskService

            self._risk_service = RiskService()
        return self._risk_service

    def assess_new_entry(self, symbol, entry_price, stop_loss, quantity, sector=None,
                         target1=None, target2=None) -> Optional[dict]:
        """Run the Phase 7 engine over a proposed entry against the live book.
        Returns a compact verdict dict, or None if the risk engine is unavailable."""
        try:
            from app.risk.assessment import evaluate_trade_risk
            from app.risk.inputs import TradeProposal

            rs = self._risk_service_obj()
            profile = rs.get_profile()[0]
            portfolio = self.to_risk_portfolio()
            proposal = TradeProposal(
                symbol=symbol, entry_price=float(entry_price),
                stop_loss=float(stop_loss), target1=target1, target2=target2,
                sector=sector, requested_quantity=int(quantity))
            a = evaluate_trade_risk(proposal, profile, portfolio)
            return {
                "verdict": a.verdict, "approved_quantity": a.approved_quantity,
                "limiting_constraint": a.limiting_constraint,
                "blocking_reasons": list(a.blocking_reasons),
                "meaning": a.verdict_meaning, "notice": a.notice,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Risk assessment unavailable for %s: %s", symbol, exc)
            return None

    # -- opening a trade ----------------------------------------------------
    def open_manual(self, *, symbol, quantity, entry_price, stop_loss=None, target1=None,
                    target2=None, sector=None, name=None, exchange="NSE", direction="long",
                    at=None, thesis="", entry_rationale="", setup_type="", notes="",
                    key=None, today=None) -> dict:
        """Record a trade the user entered OUTSIDE SwingPilot. It is recorded as
        fact; the risk engine's opinion is attached as information, not a gate."""
        quantity = int(quantity)
        if quantity <= 0:
            raise PortfolioError("quantity must be positive")
        at = at or datetime.now(timezone.utc)
        pos = TradePosition(
            symbol=symbol, exchange=exchange, name=name, sector=sector, direction=direction,
            source="manual", thesis=thesis, entry_rationale=entry_rationale,
            setup_type=setup_type, notes=notes,
            original_stop=price(stop_loss) if stop_loss is not None else None,
            stop_loss=price(stop_loss) if stop_loss is not None else None,
            original_target1=price(target1) if target1 is not None else None,
            target1=price(target1) if target1 is not None else None,
            original_target2=price(target2) if target2 is not None else None,
            target2=price(target2) if target2 is not None else None,
        )
        fill = EntryFill(quantity=quantity, price=price(entry_price), at=at,
                         charges=entry_charges(quantity, entry_price),
                         idempotency_key=key or _new_key("entry"))
        res = apply_entry(pos, fill)
        pid = self._store.save_new_position(pos, res.ledger_entries, res.transition)
        risk = self.assess_new_entry(symbol, entry_price, stop_loss, quantity, sector,
                                     target1, target2) if stop_loss is not None else None
        return {"position_id": pid, "position": pos, "risk": risk,
                "recorded_as": "manual", "risk_is_advisory": True}

    def open_from_plan(self, *, symbol, actual_entry_price, quantity, confirm,
                       actual_stop=None, at=None, notes="", key=None, refresh=False) -> dict:
        """Open a position from a Phase 6 AI plan. Requires explicit confirmation,
        preserves the plan, validates the actual fill against it and records any
        deviation. An AI recommendation is NOT assumed to be a trade taken."""
        if not confirm:
            raise PortfolioError(
                "opening from an AI plan requires explicit confirmation; a recommendation "
                "is not a trade. Re-submit with confirm=true to record it.")
        if self._decision_service is None:
            from app.services.decision_service import DecisionService

            self._decision_service = DecisionService()
        plan = self._decision_service.generate_trade_plan(symbol, refresh=refresh)
        if plan.entry_zone_low is None or plan.stop_loss is None:
            raise PortfolioError(
                f"Phase 6 produced no actionable entry/stop for {symbol}; there is nothing to open.")

        planned_entry = (round((plan.entry_zone_low + plan.entry_zone_high) / 2.0, 2)
                         if plan.entry_zone_high is not None else plan.entry_zone_low)
        stop = actual_stop if actual_stop is not None else plan.stop_loss
        deviations = []
        if abs(float(actual_entry_price) - planned_entry) / planned_entry > 0.005:
            deviations.append(
                f"actual entry {actual_entry_price} differs from planned {planned_entry}")
        if actual_stop is not None and abs(float(actual_stop) - plan.stop_loss) > 1e-6:
            deviations.append(f"actual stop {actual_stop} differs from planned {plan.stop_loss}")

        risk = self.assess_new_entry(symbol, actual_entry_price, stop, quantity,
                                     plan.sector, plan.target1, plan.target2)
        at = at or datetime.now(timezone.utc)
        pos = TradePosition(
            symbol=plan.symbol, exchange=plan.exchange or "NSE", name=plan.name,
            sector=plan.sector, direction="long", source="ai_plan",
            thesis=(plan.counter_thesis or "")[:0] or plan.setup_name or "",
            entry_rationale=plan.entry_trigger or "", setup_type=plan.setup_name or "",
            original_stop=price(plan.stop_loss), stop_loss=price(stop),
            original_target1=price(plan.target1) if plan.target1 is not None else None,
            target1=price(plan.target1) if plan.target1 is not None else None,
            original_target2=price(plan.target2) if plan.target2 is not None else None,
            target2=price(plan.target2) if plan.target2 is not None else None,
            plan_ref={
                "decision": plan.decision, "planned_entry": planned_entry,
                "planned_stop": plan.stop_loss, "target1": plan.target1, "target2": plan.target2,
                "risk_reward": plan.risk_reward, "opportunity_score": plan.opportunity_score,
                "generated_at": plan.generated_at,
            },
            notes=notes,
        )
        fill = EntryFill(quantity=int(quantity), price=price(actual_entry_price), at=at,
                         charges=entry_charges(int(quantity), actual_entry_price),
                         idempotency_key=key or _new_key("entry"))
        res = apply_entry(pos, fill)
        pid = self._store.save_new_position(pos, res.ledger_entries, res.transition)
        return {"position_id": pid, "position": pos, "risk": risk,
                "recorded_as": "ai_plan", "deviations": deviations,
                "planned_entry": planned_entry}

    def add_to_position(self, position_id, *, quantity, entry_price, at=None, key=None,
                        override_risk=False) -> dict:
        """Add to an existing position. MUST pass the Phase 7 risk engine unless
        the caller explicitly overrides (recording a real add). Never silent."""
        agg = self._load()
        pos = agg.positions.get(position_id)
        if pos is None:
            raise PortfolioError(f"position {position_id} not found")
        if pos.status in TERMINAL:
            raise PortfolioError(f"cannot add to a {pos.status} position")
        self._mark([pos])
        stop = float(pos.stop_loss) if pos.stop_loss is not None else None
        risk = self.assess_new_entry(pos.symbol, entry_price, stop or entry_price,
                                     quantity, pos.sector,
                                     float(pos.target1) if pos.target1 else None,
                                     float(pos.target2) if pos.target2 else None)
        blocked = risk is not None and risk["verdict"] in ("REJECTED", "BLOCKED_BY_RISK_LIMIT")
        if blocked and not override_risk:
            raise PortfolioError(
                f"risk engine returned {risk['verdict']} for this add; "
                f"{'; '.join(risk['blocking_reasons']) or 'portfolio limits forbid it'}. "
                "Submit override_risk=true only to record an add you actually made.")
        at = at or datetime.now(timezone.utc)
        keys = {e.idempotency_key for e in pos.entries}
        fill = EntryFill(quantity=int(quantity), price=price(entry_price), at=at,
                         charges=entry_charges(int(quantity), entry_price),
                         idempotency_key=key or _new_key("entry"))
        res = apply_entry(pos, fill, existing_keys=keys, is_add=True)
        self._store.save_position(pos, res.ledger_entries, res.transition)
        return {"position_id": position_id, "position": pos, "risk": risk,
                "risk_overridden": bool(blocked and override_risk)}

    # -- exits --------------------------------------------------------------
    def exit_position(self, position_id, *, quantity, exit_price, reason="manual",
                      at=None, note="", key=None) -> dict:
        agg = self._load()
        pos = agg.positions.get(position_id)
        if pos is None:
            raise PortfolioError(f"position {position_id} not found")
        at = at or datetime.now(timezone.utc)
        existing = {x.idempotency_key for x in pos.exits}
        res = record_exit(
            pos, quantity=int(quantity), fill_price=price(exit_price), at=at,
            charges=exit_charges(int(quantity), exit_price), reason=reason,
            idempotency_key=key or _new_key("exit"), note=note, existing_keys=existing)
        self._store.save_position(pos, res.ledger_entries, res.transition)
        return {"position_id": position_id, "position": pos,
                "realized_pnl": float(res.realized_pnl), "new_status": pos.status}

    # -- stop / target ------------------------------------------------------
    def update_stop(self, position_id, *, new_stop, reason="user update", at=None,
                    source="user") -> dict:
        agg = self._load()
        pos = agg.positions.get(position_id)
        if pos is None:
            raise PortfolioError(f"position {position_id} not found")
        if pos.status in TERMINAL:
            raise PortfolioError("cannot change the stop on a closed position")
        at = at or datetime.now(timezone.utc)
        previous = pos.stop_loss
        pos.stop_loss = price(new_stop)
        pos.last_updated = at
        self._store.save_position(pos, [], None)
        self._store.add_stop_history(position_id, {
            "previous_level": previous, "new_level": price(new_stop),
            "at": at, "reason": reason, "source": source})
        return {"position_id": position_id, "position": pos, "previous_stop": previous}

    def move_stop_to_breakeven(self, position_id, *, at=None) -> dict:
        agg = self._load()
        pos = agg.positions.get(position_id)
        if pos is None:
            raise PortfolioError(f"position {position_id} not found")
        avg = pos.average_entry_price
        if avg is None:
            raise PortfolioError("no average entry price to move the stop to")
        return self.update_stop(position_id, new_stop=avg, reason="move to breakeven",
                                at=at, source="user")

    def update_targets(self, position_id, *, target1=None, target2=None, reason="user update",
                       at=None, source="user") -> dict:
        agg = self._load()
        pos = agg.positions.get(position_id)
        if pos is None:
            raise PortfolioError(f"position {position_id} not found")
        if pos.status in TERMINAL:
            raise PortfolioError("cannot change targets on a closed position")
        at = at or datetime.now(timezone.utc)
        if target1 is not None:
            self._store.add_target_history(position_id, {
                "label": "target1", "previous_level": pos.target1, "new_level": price(target1),
                "at": at, "reason": reason, "source": source})
            pos.target1 = price(target1)
        if target2 is not None:
            self._store.add_target_history(position_id, {
                "label": "target2", "previous_level": pos.target2, "new_level": price(target2),
                "at": at, "reason": reason, "source": source})
            pos.target2 = price(target2)
        pos.last_updated = at
        self._store.save_position(pos, [], None)
        return {"position_id": position_id, "position": pos}

    # -- detail / lists -----------------------------------------------------
    def position_detail(self, position_id, today: Optional[date] = None) -> dict:
        agg = self._load()
        pos = agg.positions.get(position_id)
        if pos is None:
            raise PortfolioError(f"position {position_id} not found")
        if pos.status in ACTIVE and pos.remaining_quantity > 0:
            self._mark([pos], today=today)
        return {
            "position": pos,
            "valuation": valuation_view(pos),
            "events": self._store.events(position_id),
            "stop_history": self._store.stop_history(position_id),
            "target_history": self._store.target_history(position_id),
            "journal": self._store.get_journal(position_id),
        }

    def open_positions(self, today: Optional[date] = None) -> List[TradePosition]:
        agg = self._load()
        openp, _ = self._split(agg)
        self._mark(openp, today=today)
        return openp

    def closed_trades(self, limit: int = 50, offset: int = 0) -> Tuple[List[TradePosition], int]:
        agg = self._load()
        _, closed = self._split(agg)
        closed.sort(key=lambda p: (max((x.at for x in p.exits)) if p.exits else datetime.min.replace(tzinfo=timezone.utc)),
                    reverse=True)
        return closed[offset:offset + limit], len(closed)

    # -- journal ------------------------------------------------------------
    def get_journal(self, position_id) -> dict:
        return self._store.get_journal(position_id)

    def update_journal(self, position_id, fields: dict) -> dict:
        agg = self._load()
        if position_id not in agg.positions:
            raise PortfolioError(f"position {position_id} not found")
        clean = {k: v for k, v in fields.items() if v is not None}
        self._store.upsert_journal(position_id, clean)
        return self._store.get_journal(position_id)

    # -- analytics / history / reconciliation / context --------------------
    def analytics(self, today: Optional[date] = None) -> Performance:
        agg = self._load()
        return performance(list(agg.positions.values()), as_of=today)

    def equity_history(self) -> List[dict]:
        return [
            {"at": str(s["at"]), "equity": float(s["equity"]), "cash": float(s["cash"]),
             "invested": float(s["invested"]),
             "realized_pnl": float(s.get("realized_pnl", ZERO)),
             "unrealized_pnl": (None if s.get("unrealized_pnl") is None else float(s["unrealized_pnl"]))}
            for s in self._store.snapshots()
        ]

    def snapshot_now(self, today: Optional[date] = None) -> dict:
        acct = self.capital_summary(today=today)
        at = today or datetime.now(timezone.utc).date()
        snap = {
            "at": at, "equity": acct.total_equity or acct.available_cash,
            "cash": acct.available_cash, "invested": acct.invested_capital,
            "realized_pnl": acct.realized_pnl, "unrealized_pnl": acct.unrealized_pnl,
            "meta": {},
        }
        self._store.save_snapshot(snap)
        return {"at": str(at), "equity": float(snap["equity"])}

    def reconcile(self) -> Reconciliation:
        agg = self._load()
        return reconcile(agg.ledger, list(agg.positions.values()))

    def ai_context(self, today: Optional[date] = None, restrictions=None) -> PortfolioContext:
        agg = self._load()
        allpos = list(agg.positions.values())
        openp, closed = self._split(agg)
        self._mark(openp, today=today)
        acct = capital_account(agg.ledger, openp, all_positions_for_realized=allpos)
        perf = performance(allpos, as_of=today)
        return build_context(acct, openp, closed, perf, restrictions=restrictions, as_of=today)
