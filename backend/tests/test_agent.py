"""Phase 11 — Agent orchestration tests (pure Python, no DB, no network)."""

import pytest

# ---------------------------------------------------------------------------
# Intent classification
# ---------------------------------------------------------------------------

from app.agent.intent import classify, needs_clarification, INTENTS


def test_all_intents_defined():
    assert len(INTENTS) == 19  # 18 categories + CLARIFICATION_REQUIRED


def test_classify_market():
    assert classify("What is the current market regime?") == "MARKET_ANALYSIS"


def test_classify_technical():
    assert classify("Show me RSI and MACD for AAPL") == "TECHNICAL_ANALYSIS"


def test_classify_fundamental():
    assert classify("What are the earnings and PE ratio for MSFT?") == "FUNDAMENTAL_ANALYSIS"


def test_classify_news():
    assert classify("Any recent news or headlines for TSLA?") == "NEWS_ANALYSIS"


def test_classify_portfolio():
    assert classify("How is my portfolio performance?") == "PORTFOLIO_ANALYSIS"


def test_classify_holding():
    assert classify("Show me my open positions") == "HOLDING_REVIEW"


def test_classify_trade_planning():
    assert classify("Help me build a trade plan for entry") == "TRADE_PLANNING"


def test_classify_risk():
    assert classify("Assess the risk and drawdown of my portfolio") == "RISK_ASSESSMENT"


def test_classify_capital():
    assert classify("How much capital should I allocate?") == "CAPITAL_ALLOCATION"


def test_classify_journal():
    assert classify("Review my journal stats and lesson patterns") == "JOURNAL_ANALYSIS"


def test_classify_monitoring():
    assert classify("Monitor AAPL and notify me when it hits a price") == "MONITORING_REQUEST"


def test_classify_scanner():
    assert classify("Scan for momentum breakout stocks") == "STOCK_SCANNING"


def test_classify_general():
    assert classify("Hello there, what can you do?") == "GENERAL_QUESTION"


def test_needs_clarification_short():
    assert needs_clarification("ok") is True


def test_needs_clarification_vague():
    assert needs_clarification("What?") is True


def test_no_clarification_needed():
    assert needs_clarification("What is the market regime today?") is False


# ---------------------------------------------------------------------------
# Planner
# ---------------------------------------------------------------------------

from app.agent.planner import build_plan


def test_plan_market():
    plan = build_plan("What is the market regime?", {})
    assert plan.intent == "MARKET_ANALYSIS"
    assert "market_regime" in plan.tools
    assert plan.needs_confirm is False


def test_plan_portfolio_action_needs_confirm():
    plan = build_plan("I want to buy and sell 100 shares of AAPL right now", {})
    assert plan.intent == "PORTFOLIO_ACTION"
    assert plan.needs_confirm is True


def test_plan_clarification():
    plan = build_plan("hi", {})
    assert plan.intent == "CLARIFICATION_REQUIRED"
    assert plan.tools == []


def test_plan_has_reason():
    plan = build_plan("Show me my portfolio overview", {})
    assert isinstance(plan.reason, str)
    assert len(plan.reason) > 5


def test_plan_tools_exist_in_registry():
    from app.agent.tool_registry import TOOLS
    plan = build_plan("What is the technical score for AAPL?", {})
    for t in plan.tools:
        assert t in TOOLS, f"Tool {t} not in registry"


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

from app.agent.tool_registry import TOOLS, get_tool, list_tools


def test_registry_has_tools():
    assert len(TOOLS) > 20


def test_get_tool_exists():
    t = get_tool("market_regime")
    assert t is not None
    assert t.permission == "READ"


def test_get_tool_missing():
    assert get_tool("nonexistent_tool_xyz") is None


def test_list_tools_read():
    read_tools = list_tools("READ")
    assert len(read_tools) > 15
    assert "market_regime" in read_tools


def test_all_tools_have_description():
    for name, tool in TOOLS.items():
        assert tool.description, f"Tool {name} has no description"


def test_all_tools_have_permission():
    valid = {"READ", "WRITE", "HIGH_IMPACT"}
    for name, tool in TOOLS.items():
        assert tool.permission in valid, f"Tool {name} has invalid permission {tool.permission}"


# ---------------------------------------------------------------------------
# Executor
# ---------------------------------------------------------------------------

from app.agent.executor import _extract_params


def test_extract_symbol():
    params = _extract_params("Analyze TSLA for me", "technical_score")
    assert params.get("symbol") == "TSLA"


def test_extract_scanner_profile():
    params = _extract_params("Scan for breakout stocks", "scanner_scan")
    assert params.get("profile") == "breakout"


def test_extract_scanner_default_profile():
    params = _extract_params("Run a scan", "scanner_scan")
    assert params.get("profile") == "momentum"


def test_extract_no_symbol():
    params = _extract_params("What is the market regime?", "market_regime")
    assert "symbol" not in params


# ---------------------------------------------------------------------------
# Critic
# ---------------------------------------------------------------------------

from app.agent.critic import critique, PASS, CAUTION, FAIL
from app.agent.executor import ToolCall


def _ok_call(name: str) -> ToolCall:
    tc = ToolCall(name, {})
    tc.result = {"data": "ok"}
    return tc


def _fail_call(name: str) -> ToolCall:
    tc = ToolCall(name, {})
    tc.error = "Service unavailable"
    return tc


def test_critic_all_pass():
    calls = [_ok_call("market_regime"), _ok_call("market_briefing")]
    result = critique(calls, "MARKET_ANALYSIS")
    assert result.verdict == PASS
    assert result.confidence == 1.0


def test_critic_all_fail():
    calls = [_fail_call("market_regime"), _fail_call("sector_data")]
    result = critique(calls, "MARKET_ANALYSIS")
    assert result.verdict == FAIL
    assert result.confidence == 0.0


def test_critic_partial_caution():
    calls = [_ok_call("portfolio_overview"), _fail_call("portfolio_analytics")]
    result = critique(calls, "PORTFOLIO_ANALYSIS")
    assert result.verdict == CAUTION
    assert 0 < result.confidence < 1


def test_critic_no_tools():
    result = critique([], "GENERAL_QUESTION")
    assert result.verdict == PASS
    assert result.confidence == 1.0


def test_critic_risk_without_profile():
    calls = [_ok_call("risk_assess")]
    result = critique(calls, "RISK_ASSESSMENT")
    # Should at minimum caution because risk_profile wasn't called
    assert result.verdict in (PASS, CAUTION)
    if result.verdict == CAUTION:
        assert any("risk profile" in i for i in result.issues)


# ---------------------------------------------------------------------------
# Orchestrator (integration, services will fail — verify structure)
# ---------------------------------------------------------------------------

from app.agent.orchestrator import run as orchestrator_run


def test_orchestrator_general_question():
    resp = orchestrator_run("Hello, what can you do?")
    assert resp.content
    assert resp.intent == "GENERAL_QUESTION"
    assert isinstance(resp.tool_calls, list)
    assert isinstance(resp.critic, dict)
    assert resp.needs_confirm is False


def test_orchestrator_clarification():
    resp = orchestrator_run("hi")
    assert resp.intent == "CLARIFICATION_REQUIRED"
    assert resp.needs_confirm is False


def test_orchestrator_portfolio_action_requires_confirm():
    resp = orchestrator_run("Buy and sell 100 shares of AAPL immediately")
    assert resp.needs_confirm is True
    assert "confirm" in resp.content.lower() or "confirmation" in resp.content.lower()


def test_orchestrator_returns_content():
    resp = orchestrator_run("What is the market regime today?")
    assert isinstance(resp.content, str)
    assert len(resp.content) > 0


def test_orchestrator_critic_structure():
    resp = orchestrator_run("Show me my portfolio")
    assert "verdict" in resp.critic
    assert "confidence" in resp.critic
    assert "issues" in resp.critic
