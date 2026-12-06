"""Convert Phase 8 engine objects (Decimal) into API schemas (float).

A None stays None — an unknown value is never coerced to zero.
"""

from typing import Optional

from app.portfolio.money import ZERO
from app.schemas import portfolio as schema


def _f(value) -> Optional[float]:
    return None if value is None else float(value)


def capital(acct) -> schema.CapitalSummaryOut:
    return schema.CapitalSummaryOut(
        net_contributed=float(acct.net_contributed),
        deposits=float(acct.deposits), withdrawals=float(acct.withdrawals),
        available_cash=float(acct.available_cash),
        invested_capital=float(acct.invested_capital),
        reserved_capital=float(acct.reserved_capital),
        realized_pnl=float(acct.realized_pnl),
        unrealized_pnl=_f(acct.unrealized_pnl),
        open_market_value=_f(acct.open_market_value),
        total_equity=_f(acct.total_equity),
        total_charges=float(acct.total_charges),
        capital_utilization_pct=acct.capital_utilization_pct,
        prices_missing=list(acct.prices_missing), note=acct.note,
    )


def position(p) -> schema.PositionOut:
    return schema.PositionOut(
        position_id=p.position_id, symbol=p.symbol, name=p.name, exchange=p.exchange,
        sector=p.sector, direction=p.direction, status=p.status, source=p.source,
        total_bought=p.total_bought, remaining_quantity=p.remaining_quantity,
        quantity_exited=p.total_exited,
        average_entry_price=_f(p.average_entry_price),
        invested_amount=float(p.invested_amount),
        current_price=_f(p.current_price), market_value=_f(p.market_value),
        unrealized_pnl=_f(p.unrealized_pnl), realized_pnl=float(p.realized_pnl),
        return_pct=p.return_pct, stop_loss=_f(p.stop_loss), original_stop=_f(p.original_stop),
        target1=_f(p.target1), target2=_f(p.target2),
        risk_per_share=_f(p.risk_per_share), total_remaining_risk=_f(p.total_remaining_risk),
        stop_breached=p.stop_breached, holding_days=p.holding_days(),
        price_stale=p.price_stale,
        price_as_of=p.price_as_of.isoformat() if p.price_as_of else None,
        price_source=p.price_source, setup_type=p.setup_type,
        opened_at=p.opened_at.isoformat() if p.opened_at else None,
    )


def performance(perf) -> schema.PerformanceOut:
    return schema.PerformanceOut(
        closed_trades=perf.closed_trades, has_history=perf.has_history,
        low_confidence=perf.low_confidence, realized_pnl=float(perf.realized_pnl),
        gross_profit=float(perf.gross_profit), gross_loss=float(perf.gross_loss),
        winning_trades=perf.winning_trades, losing_trades=perf.losing_trades,
        break_even_trades=perf.break_even_trades, win_rate_pct=perf.win_rate_pct,
        loss_rate_pct=perf.loss_rate_pct, profit_factor=perf.profit_factor,
        average_win=_f(perf.average_win), average_loss=_f(perf.average_loss),
        average_return_per_trade=_f(perf.average_return_per_trade),
        best_trade=_f(perf.best_trade), worst_trade=_f(perf.worst_trade),
        longest_winning_streak=perf.longest_winning_streak,
        longest_losing_streak=perf.longest_losing_streak,
        average_holding_days=perf.average_holding_days, monthly=perf.monthly,
        formula_notes=perf.formula_notes, note=perf.note,
    )


def overview(data) -> schema.OverviewOut:
    return schema.OverviewOut(
        persistence_available=data["persistence_available"], note=data["note"],
        account=capital(data["account"]), open_count=data["open_count"],
        closed_count=data["closed_count"],
        open_positions=[position(p) for p in data["open_positions"]],
        performance=performance(data["performance"]),
    )


def ledger_entry(e) -> schema.LedgerEntryOut:
    return schema.LedgerEntryOut(
        kind=e.kind, amount=float(e.amount), cash_delta=float(e.cash_delta),
        at=e.at.isoformat(), symbol=e.symbol, position_id=e.position_id,
        reason=e.reason, note=e.note, idempotency_key=e.idempotency_key,
    )


def risk(r) -> Optional[schema.RiskVerdictOut]:
    if r is None:
        return None
    return schema.RiskVerdictOut(
        verdict=r["verdict"], approved_quantity=r["approved_quantity"],
        limiting_constraint=r.get("limiting_constraint"),
        blocking_reasons=r.get("blocking_reasons", []),
        meaning=r.get("meaning", ""), notice=r.get("notice", ""),
    )


def open_result(data) -> schema.OpenResultOut:
    return schema.OpenResultOut(
        position_id=data["position_id"], recorded_as=data["recorded_as"],
        position=position(data["position"]), risk=risk(data.get("risk")),
        risk_is_advisory=data.get("risk_is_advisory", False),
        deviations=data.get("deviations", []), planned_entry=data.get("planned_entry"),
        risk_overridden=data.get("risk_overridden", False),
    )


def exit_result(data) -> schema.ExitResultOut:
    return schema.ExitResultOut(
        position_id=data["position_id"], realized_pnl=data["realized_pnl"],
        new_status=data["new_status"], position=position(data["position"]),
    )


def _transition(e) -> schema.TransitionOut:
    at = e["at"]
    return schema.TransitionOut(
        previous=e["previous"], new=e["new"],
        at=at.isoformat() if hasattr(at, "isoformat") else str(at),
        reason=e["reason"], related_transaction=e.get("related_transaction"),
        price=_f(e.get("price")))


def _level(e) -> schema.LevelChangeOut:
    at = e["at"]
    return schema.LevelChangeOut(
        label=e.get("label"), previous_level=_f(e.get("previous_level")),
        new_level=_f(e.get("new_level")),
        at=at.isoformat() if hasattr(at, "isoformat") else str(at),
        reason=e.get("reason", ""), source=e.get("source", "user"))


def _journal(j) -> schema.JournalOut:
    j = j or {}
    return schema.JournalOut(
        thesis=j.get("thesis", ""), entry_reason=j.get("entry_reason", ""),
        exit_rationale=j.get("exit_rationale", ""), strategy=j.get("strategy", ""),
        setup_type=j.get("setup_type", ""), market_conditions=j.get("market_conditions", ""),
        mistakes=j.get("mistakes", ""), lessons=j.get("lessons", ""),
        emotional_notes=j.get("emotional_notes", ""), tags=j.get("tags", []) or [])


def detail(data) -> schema.PositionDetailOut:
    return schema.PositionDetailOut(
        position=position(data["position"]), valuation=data["valuation"],
        events=[_transition(e) for e in data["events"]],
        stop_history=[_level(e) for e in data["stop_history"]],
        target_history=[_level(e) for e in data["target_history"]],
        journal=_journal(data["journal"]),
    )


def reconciliation(rec) -> schema.ReconciliationOut:
    return schema.ReconciliationOut(
        ok=rec.ok, ledger_cash=float(rec.ledger_cash),
        implied_cash=float(rec.implied_cash), cash_difference=float(rec.cash_difference),
        discrepancies=[schema.DiscrepancyOut(code=d.code, detail=d.detail,
                       expected=d.expected, actual=d.actual) for d in rec.discrepancies],
        checks_run=rec.checks_run,
    )
