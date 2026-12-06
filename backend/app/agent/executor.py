"""Executor — SELECT TOOLS → EXECUTE step (parallel)."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeout
from typing import Any, Dict, List, Optional

from app.agent.tool_registry import get_tool

_MAX_WORKERS = 4
_TOOL_TIMEOUT = 30  # seconds per tool call


# Words that look like stock symbols but are not
_STOPWORDS = {
    "MY", "ME", "THE", "FOR", "AND", "OR", "IN", "ON", "OF", "TO", "AT",
    "BY", "AN", "BE", "DO", "GO", "IS", "IT", "NO", "SO", "UP", "US",
    "AI", "EX", "ID", "OK", "TV", "UK", "UN", "EU", "PM", "AM",
    "SHOW", "GET", "ALL", "TOP", "NEW", "OLD", "BIG", "HOW", "WHY",
    "WHAT", "WITH", "FROM", "HAVE", "WILL", "THAT", "THIS", "THAN",
    "BEST", "LAST", "NEXT", "GIVE", "TELL", "HELP", "WANT", "NEED",
}


class ToolCall:
    def __init__(self, tool_name: str, params: Dict[str, Any]):
        self.tool_name = tool_name
        self.params = params
        self.result: Optional[Any] = None
        self.error: Optional[str] = None
        self.duration_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool": self.tool_name,
            "params": self.params,
            "result": self.result,
            "error": self.error,
            "duration_ms": self.duration_ms,
        }


def _extract_params(message: str, tool_name: str) -> Dict[str, Any]:
    """Heuristically extract parameters from the user message for a given tool."""
    params: Dict[str, Any] = {}

    # Symbol extraction — only for tools that actually need a symbol
    symbol_tools = {
        "technical_score", "technical_setups", "technical_chart",
        "fundamentals_metrics", "fundamentals_quality",
        "news_company", "risk_assess", "risk_size", "decision_assess",
    }
    if tool_name in symbol_tools:
        # Match 1-5 uppercase letters that are not stopwords
        for m in re.finditer(r"\b([A-Z]{1,5})\b", message):
            candidate = m.group(1)
            if candidate not in _STOPWORDS:
                params["symbol"] = candidate
                break

    # Sector extraction
    sectors = ["technology", "healthcare", "energy", "financials", "consumer",
               "industrials", "materials", "utilities", "real estate", "communication"]
    for s in sectors:
        if s in message.lower():
            params["sector"] = s
            break

    # Strategy ID
    sid_match = re.search(r"strategy[^\d]*(\d+)", message.lower())
    if sid_match:
        params["strategy_id"] = int(sid_match.group(1))

    # Profile for scanner
    if tool_name == "scanner_scan":
        for p in ["momentum", "value", "breakout", "reversal", "growth"]:
            if p in message.lower():
                params["profile"] = p
                break
        params.setdefault("profile", "momentum")

    # entry / stop for risk tools
    if tool_name in ("risk_size", "risk_assess"):
        ep = re.search(r"entry[:\s@atof]{0,5}(\d+\.?\d*)", message.lower())
        sp = re.search(r"(?:stop|sl|stop.loss)[:\s@atof]{0,5}(\d+\.?\d*)", message.lower())
        if ep:
            val = float(ep.group(1))
            params["entry"] = val
            params["entry_price"] = val
        if sp:
            val = float(sp.group(1))
            params["stop"] = val
            params["stop_loss"] = val

    return params


def _run_one(
    name: str,
    message: str,
    symbol: str | None = None,
    entry_price: float | None = None,
    stop_loss: float | None = None,
) -> ToolCall:
    """Run a single tool and return a populated ToolCall."""
    tool = get_tool(name)
    if tool is None:
        tc = ToolCall(name, {})
        tc.error = f"Tool '{name}' not found in registry"
        return tc

    params = _extract_params(message, name)
    # Merge plan-level extras (planner already extracted these from the message)
    if symbol and "symbol" not in params:
        params["symbol"] = symbol
    if entry_price is not None and name in ("risk_assess", "risk_size"):
        params.setdefault("entry_price", entry_price)
        params.setdefault("entry", entry_price)
    if stop_loss is not None and name in ("risk_assess", "risk_size"):
        params.setdefault("stop_loss", stop_loss)
        params.setdefault("stop", stop_loss)
    missing = [p for p in tool.required_params if p not in params]
    if missing:
        tc = ToolCall(name, params)
        tc.error = f"Missing required params: {missing}"
        return tc

    tc = ToolCall(name, params)
    t0 = time.perf_counter()
    try:
        tc.result = tool.run(**params)
    except Exception as exc:
        tc.error = str(exc)
    finally:
        tc.duration_ms = round((time.perf_counter() - t0) * 1000, 1)
    return tc


def execute_plan(
    tool_names: List[str],
    message: str,
    symbol: str | None = None,
    entry_price: float | None = None,
    stop_loss: float | None = None,
) -> List[ToolCall]:
    """Execute all tools in the plan in parallel with per-tool timeout."""
    if not tool_names:
        return []

    if len(tool_names) == 1:
        return [_run_one(tool_names[0], message, symbol=symbol, entry_price=entry_price, stop_loss=stop_loss)]

    results: Dict[str, ToolCall] = {}
    with ThreadPoolExecutor(max_workers=min(_MAX_WORKERS, len(tool_names))) as pool:
        futures = {
            pool.submit(_run_one, name, message, symbol=symbol, entry_price=entry_price, stop_loss=stop_loss): name
            for name in tool_names
        }
        for future in as_completed(futures, timeout=_TOOL_TIMEOUT + 2):
            name = futures[future]
            try:
                results[name] = future.result(timeout=_TOOL_TIMEOUT)
            except FuturesTimeout:
                tc = ToolCall(name, {})
                tc.error = f"Tool '{name}' timed out after {_TOOL_TIMEOUT}s"
                results[name] = tc
            except Exception as exc:
                tc = ToolCall(name, {})
                tc.error = str(exc)
                results[name] = tc

    # Fill in any that never completed
    for name in tool_names:
        if name not in results:
            tc = ToolCall(name, {})
            tc.error = "Tool did not complete in time"
            results[name] = tc

    return [results[name] for name in tool_names if name in results]
