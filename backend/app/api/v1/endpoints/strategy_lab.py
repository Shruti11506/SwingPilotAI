"""Phase 9 — Strategy Lab & Backtesting API endpoints.

All backtest operations are completely isolated from live portfolio data.
Simulated trades NEVER appear in trade_positions or portfolio_ledger.

Routes:
  GET  /strategy-lab/templates                     — list 8 built-in templates
  POST /strategy-lab/templates/{key}/instantiate   — create strategy from template
  GET  /strategy-lab/strategies                    — list all strategies
  POST /strategy-lab/strategies                    — create custom strategy
  GET  /strategy-lab/strategies/{id}               — get one strategy (with rules)
  PUT  /strategy-lab/strategies/{id}               — update strategy
  DELETE /strategy-lab/strategies/{id}             — soft-delete strategy
  POST /strategy-lab/backtest/runs                 — create + execute a backtest run
  GET  /strategy-lab/backtest/runs                 — list runs
  GET  /strategy-lab/backtest/runs/{id}            — get run summary
  GET  /strategy-lab/backtest/runs/{id}/trades     — get per-trade records
  GET  /strategy-lab/backtest/runs/{id}/equity     — get equity curve
  GET  /strategy-lab/backtest/runs/{id}/status     — poll run status
  POST /strategy-lab/backtest/compare              — compare multiple runs
  GET  /strategy-lab/experiments                   — list experiments
  POST /strategy-lab/experiments                   — create experiment
  GET  /strategy-lab/indicators                    — list all supported indicators
  POST /strategy-lab/research/analyse              — AI interpretation of backtest results
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.strategy.backtest_service import (
    compare_runs,
    create_experiment,
    create_run,
    execute_run,
    get_run,
    list_experiments,
    list_runs,
)
from app.strategy.service import (
    create_from_template,
    create_strategy,
    delete_strategy,
    get_strategy,
    list_strategies,
    list_templates,
    update_strategy,
)

router = APIRouter(prefix="/strategy-lab", tags=["strategy-lab"])

# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------


class RuleIn(BaseModel):
    rule_type: str = Field(..., pattern="^(entry|exit|filter)$")
    seq: int = 0
    left_indicator: str
    left_params: Dict[str, Any] = {}
    operator: str
    right_type: str = "value"
    right_value: Optional[float] = None
    right_indicator: Optional[str] = None
    right_params: Dict[str, Any] = {}
    label: str = ""


class StrategyIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: str = ""
    direction: str = "long"
    entry_logic: str = "AND"
    exit_logic: str = "AND"
    tags: List[str] = []
    rules: List[RuleIn] = []


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    direction: Optional[str] = None
    entry_logic: Optional[str] = None
    exit_logic: Optional[str] = None
    tags: Optional[List[str]] = None
    is_active: Optional[bool] = None
    rules: Optional[List[RuleIn]] = None


class RunIn(BaseModel):
    strategy_id: Optional[int] = None
    symbols: List[str] = Field(..., min_length=1)
    start_date: str = Field(..., description="YYYY-MM-DD")
    end_date: str = Field(..., description="YYYY-MM-DD")
    initial_capital: float = Field(..., gt=0)
    commission_pct: float = 0.001
    slippage_pct: float = 0.001
    benchmark_symbol: Optional[str] = None
    position_sizing: str = "fixed_pct"
    position_size_pct: Optional[float] = 0.10
    max_open_positions: int = 10
    experiment_id: Optional[int] = None
    # Inline rules (used if strategy_id is not supplied)
    entry_rules: List[RuleIn] = []
    exit_rules: List[RuleIn] = []
    filter_rules: List[RuleIn] = []


class CompareIn(BaseModel):
    run_ids: List[int] = Field(..., min_length=2)


class ExperimentIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: str = ""
    tags: List[str] = []


class ResearchIn(BaseModel):
    run_id: int
    question: str = Field(..., min_length=1, max_length=1000)


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------


@router.get("/templates")
def get_templates() -> List[Dict[str, Any]]:
    """List all 8 built-in strategy templates."""
    return list_templates()


@router.post("/templates/{template_key}/instantiate")
def instantiate_template(
    template_key: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Create a Strategy record from a built-in template."""
    result = create_from_template(db, template_key)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Template '{template_key}' not found.")
    return result


# ---------------------------------------------------------------------------
# Strategies CRUD
# ---------------------------------------------------------------------------


@router.get("/strategies")
def get_strategies(
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    return list_strategies(db, active_only=active_only)


@router.post("/strategies", status_code=201)
def post_strategy(
    body: StrategyIn,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    payload = body.model_dump()
    return create_strategy(
        db,
        name=payload["name"],
        description=payload.get("description", ""),
        direction=payload.get("direction", "long"),
        entry_logic=payload.get("entry_logic", "AND"),
        exit_logic=payload.get("exit_logic", "AND"),
        rules=payload.get("rules", []),
    )


@router.get("/strategies/{strategy_id}")
def get_strategy_detail(
    strategy_id: int,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    result = get_strategy(db, strategy_id)
    if not result:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    return result


@router.put("/strategies/{strategy_id}")
def put_strategy(
    strategy_id: int,
    body: StrategyUpdate,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    payload = {k: v for k, v in body.model_dump().items() if v is not None}
    result = update_strategy(db, strategy_id, payload)
    if not result:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    return result


@router.delete("/strategies/{strategy_id}", status_code=204)
def remove_strategy(
    strategy_id: int,
    db: Session = Depends(get_db),
) -> None:
    ok = delete_strategy(db, strategy_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Strategy not found.")


# ---------------------------------------------------------------------------
# Backtest runs
# ---------------------------------------------------------------------------


def _load_rules_for_run(
    db: Session,
    body: RunIn,
) -> tuple:
    """Resolve entry/exit/filter rules from strategy_id or inline."""
    if body.strategy_id:
        s = get_strategy(db, body.strategy_id)
        if not s:
            raise HTTPException(status_code=404, detail=f"Strategy {body.strategy_id} not found.")
        entry_rules = [r for r in s["rules"] if r["rule_type"] == "entry"]
        exit_rules  = [r for r in s["rules"] if r["rule_type"] == "exit"]
        filter_rules = [r for r in s["rules"] if r["rule_type"] == "filter"]
        snapshot = s
    else:
        entry_rules  = [r.model_dump() for r in body.entry_rules]
        exit_rules   = [r.model_dump() for r in body.exit_rules]
        filter_rules = [r.model_dump() for r in body.filter_rules]
        snapshot = {}
    return entry_rules, exit_rules, filter_rules, snapshot


@router.post("/backtest/runs", status_code=202)
def start_backtest(
    body: RunIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Create a backtest run record (status: pending) and kick off execution
    in the background.  Returns immediately with the run id; poll /status
    to check progress."""
    entry_rules, exit_rules, filter_rules, snapshot = _load_rules_for_run(db, body)

    payload = body.model_dump(exclude={"entry_rules", "exit_rules", "filter_rules"})
    payload["strategy_snapshot"] = snapshot
    run_dict = create_run(db, payload)
    run_id = run_dict["id"]

    # Fire and forget — engine runs in a threadpool via BackgroundTasks
    background_tasks.add_task(
        _run_in_background, run_id, entry_rules, exit_rules, filter_rules
    )
    return run_dict


def _run_in_background(
    run_id: int,
    entry_rules: list,
    exit_rules: list,
    filter_rules: list,
) -> None:
    """Background task wrapper — creates its own DB session."""
    from app.db.session import get_session_factory
    session = get_session_factory()()
    try:
        execute_run(session, run_id, entry_rules, exit_rules, filter_rules)
    except Exception:
        pass  # error already persisted in run.error_message
    finally:
        session.close()


@router.get("/backtest/runs")
def get_runs(
    strategy_id: Optional[int] = None,
    experiment_id: Optional[int] = None,
    limit: int = Query(50, le=200),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    return list_runs(db, strategy_id=strategy_id, experiment_id=experiment_id, limit=limit)


@router.get("/backtest/runs/{run_id}")
def get_run_summary(
    run_id: int,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    result = get_run(db, run_id)
    if not result:
        raise HTTPException(status_code=404, detail="Run not found.")
    return result


@router.get("/backtest/runs/{run_id}/status")
def get_run_status(
    run_id: int,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    result = get_run(db, run_id)
    if not result:
        raise HTTPException(status_code=404, detail="Run not found.")
    return {
        "id": result["id"],
        "status": result["status"],
        "total_trades": result["total_trades"],
        "started_at": result["started_at"],
        "completed_at": result["completed_at"],
        "error_message": result["error_message"],
    }


@router.get("/backtest/runs/{run_id}/trades")
def get_run_trades(
    run_id: int,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    result = get_run(db, run_id, include_trades=True)
    if not result:
        raise HTTPException(status_code=404, detail="Run not found.")
    return {"run_id": run_id, "trades": result.get("trades", [])}


@router.get("/backtest/runs/{run_id}/equity")
def get_run_equity(
    run_id: int,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    result = get_run(db, run_id, include_curve=True)
    if not result:
        raise HTTPException(status_code=404, detail="Run not found.")
    return {"run_id": run_id, "equity_curve": result.get("equity_curve", [])}


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------


@router.post("/backtest/compare")
def compare_backtest_runs(
    body: CompareIn,
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Return metrics for 2+ runs side by side."""
    if len(body.run_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 run IDs required.")
    return compare_runs(db, body.run_ids)


# ---------------------------------------------------------------------------
# Experiments
# ---------------------------------------------------------------------------


@router.get("/experiments")
def get_experiments(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    return list_experiments(db)


@router.post("/experiments", status_code=201)
def post_experiment(
    body: ExperimentIn,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return create_experiment(db, body.name, body.description, body.tags)


# ---------------------------------------------------------------------------
# Supported indicators (reference)
# ---------------------------------------------------------------------------

SUPPORTED_INDICATORS = [
    {"name": "price_close",           "label": "Close Price",                "params": []},
    {"name": "price_open",            "label": "Open Price",                 "params": []},
    {"name": "price_high",            "label": "High Price",                 "params": []},
    {"name": "price_low",             "label": "Low Price",                  "params": []},
    {"name": "price_volume",          "label": "Volume",                     "params": []},
    {"name": "ema",                   "label": "EMA",                        "params": [{"name": "period", "default": 20}]},
    {"name": "sma",                   "label": "SMA",                        "params": [{"name": "period", "default": 20}]},
    {"name": "rsi",                   "label": "RSI",                        "params": [{"name": "period", "default": 14}]},
    {"name": "atr",                   "label": "ATR",                        "params": [{"name": "period", "default": 14}]},
    {"name": "macd_line",             "label": "MACD Line",                  "params": [{"name": "fast", "default": 12}, {"name": "slow", "default": 26}, {"name": "signal", "default": 9}]},
    {"name": "macd_signal",           "label": "MACD Signal",                "params": [{"name": "fast", "default": 12}, {"name": "slow", "default": 26}, {"name": "signal", "default": 9}]},
    {"name": "macd_hist",             "label": "MACD Histogram",             "params": [{"name": "fast", "default": 12}, {"name": "slow", "default": 26}, {"name": "signal", "default": 9}]},
    {"name": "bb_upper",              "label": "Bollinger Upper Band",       "params": [{"name": "period", "default": 20}, {"name": "std", "default": 2.0}]},
    {"name": "bb_mid",                "label": "Bollinger Mid Band",         "params": [{"name": "period", "default": 20}, {"name": "std", "default": 2.0}]},
    {"name": "bb_lower",              "label": "Bollinger Lower Band",       "params": [{"name": "period", "default": 20}, {"name": "std", "default": 2.0}]},
    {"name": "adx",                   "label": "ADX",                        "params": [{"name": "period", "default": 14}]},
    {"name": "relative_volume",       "label": "Relative Volume",            "params": [{"name": "period", "default": 20}]},
    {"name": "historical_volatility", "label": "Historical Volatility",      "params": [{"name": "period", "default": 20}]},
    {"name": "roc",                   "label": "Rate of Change",             "params": [{"name": "period", "default": 10}]},
    {"name": "gap_pct",               "label": "Gap %",                      "params": []},
    {"name": "slope_pct",             "label": "Slope %",                    "params": [{"name": "period", "default": 10}]},
    {"name": "distance_pct",          "label": "Distance from MA %",         "params": [{"name": "period", "default": 20}, {"name": "ref", "default": "sma"}]},
    {"name": "percentile_rank",       "label": "Percentile Rank",            "params": [{"name": "period", "default": 52}]},
]

SUPPORTED_OPERATORS = [
    {"op": ">",             "label": "Greater than"},
    {"op": "<",             "label": "Less than"},
    {"op": ">=",            "label": "Greater than or equal"},
    {"op": "<=",            "label": "Less than or equal"},
    {"op": "==",            "label": "Equal to"},
    {"op": "crosses_above", "label": "Crosses above"},
    {"op": "crosses_below", "label": "Crosses below"},
    {"op": "is_true",       "label": "Is true"},
]


@router.get("/indicators")
def get_indicators() -> Dict[str, Any]:
    return {
        "indicators": SUPPORTED_INDICATORS,
        "operators": SUPPORTED_OPERATORS,
    }


# ---------------------------------------------------------------------------
# Strategy Research Assistant (AI on structured data, not calculations)
# ---------------------------------------------------------------------------


@router.post("/research/analyse")
def analyse_backtest(
    body: ResearchIn,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """AI interpretation of a completed backtest.

    The engine already computed all numbers deterministically.  This endpoint
    retrieves those results and formats them for the AI to interpret, returning
    a structured analysis.  The AI never re-calculates any financial figures.
    """
    run = get_run(db, body.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found.")
    if run["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Run is not completed (status: {run['status']}).")

    metrics = run.get("metrics", {})
    risk    = run.get("risk_metrics", {})
    bench   = run.get("benchmark_metrics", {})

    # Build structured summary for AI context
    summary_lines = [
        f"Backtest run #{run['id']} over {run['start_date']} to {run['end_date']}.",
        f"Symbols: {', '.join(run['symbols'])}. Initial capital: {run['initial_capital']:,.0f}.",
        f"Total return: {metrics.get('total_return_pct', 'N/A')}%. CAGR: {metrics.get('cagr_pct', 'N/A')}%.",
        f"Sharpe: {metrics.get('sharpe_ratio', 'N/A')}, Sortino: {metrics.get('sortino_ratio', 'N/A')}, Calmar: {metrics.get('calmar_ratio', 'N/A')}.",
        f"Max drawdown: {metrics.get('max_drawdown_pct', 'N/A')}% over {metrics.get('max_drawdown_duration_days', 'N/A')} days.",
        f"Win rate: {metrics.get('win_rate_pct', 'N/A')}% across {metrics.get('total_trades', 'N/A')} trades.",
        f"Avg win: {metrics.get('avg_win_pct', 'N/A')}%, avg loss: {metrics.get('avg_loss_pct', 'N/A')}%. Profit factor: {metrics.get('profit_factor', 'N/A')}.",
        f"Max consecutive losses: {metrics.get('consecutive_losses_max', 'N/A')}.",
        f"Benchmark total return: {bench.get('total_return_pct', 'N/A')}%. Benchmark Sharpe: {bench.get('sharpe_ratio', 'N/A')}.",
        f"User question: {body.question}",
    ]
    structured_context = "\n".join(summary_lines)

    # NOTE: in a full implementation this would call the app's LLM client.
    analysis = (
        f"Based on the backtest results:\n\n{structured_context}\n\n"
        "[AI analysis: Connect an LLM client in app/ai/client.py to populate this field "
        "with model-generated interpretation.  All numbers above come from the deterministic "
        "engine — the AI only interprets, never recalculates.]"
    )

    return {
        "run_id": body.run_id,
        "question": body.question,
        "structured_context": structured_context,
        "analysis": analysis,
        "metrics_used": metrics,
        "risk_used": risk,
        "benchmark_used": bench,
    }
