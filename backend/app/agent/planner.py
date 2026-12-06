"""Planner — UNDERSTAND → PLAN step of the orchestration loop."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.agent.intent import classify, needs_clarification
from app.agent.tool_registry import TOOLS

# Words that are NOT ticker symbols
_STOPWORDS = {
    "I", "A", "MY", "ME", "THE", "FOR", "AND", "OR", "IN", "ON", "OF", "TO", "AT",
    "BY", "AN", "BE", "DO", "GO", "IS", "IT", "NO", "SO", "UP", "US",
    "AI", "EX", "ID", "OK", "TV", "UK", "UN", "EU", "PM", "AM",
    "SHOW", "GET", "ALL", "TOP", "NEW", "OLD", "BIG", "HOW", "WHY",
    "WHAT", "WITH", "FROM", "HAVE", "WILL", "THAT", "THIS", "THAN",
    "BEST", "LAST", "NEXT", "GIVE", "TELL", "HELP", "WANT", "NEED",
    "RISK", "STOP", "LOSS", "PLAN", "HOLD", "SELL", "BUY", "LONG",
    "SHORT", "ENTRY", "EXIT", "SIZE", "OPEN", "CLOSE",
}

# ── Company name → NSE ticker map ─────────────────────────────────────────
# Covers common Indian blue-chips + variants (typos, partial names, common aliases).
# Keys are lowercase for case-insensitive matching.
_COMPANY_NAMES: Dict[str, str] = {
    # Nifty 50 & popular NSE stocks
    "reliance": "RELIANCE", "reliance industries": "RELIANCE", "ril": "RELIANCE",
    "tcs": "TCS", "tata consultancy": "TCS", "tata consultancy services": "TCS",
    "infosys": "INFY", "infy": "INFY", "infosys technologies": "INFY",
    "hdfc bank": "HDFCBANK", "hdfcbank": "HDFCBANK", "hdfc": "HDFCBANK",
    "icici bank": "ICICIBANK", "icicibank": "ICICIBANK", "icici": "ICICIBANK",
    "wipro": "WIPRO",
    "hcl": "HCLTECH", "hcl tech": "HCLTECH", "hcl technologies": "HCLTECH",
    "axis bank": "AXISBANK", "axisbank": "AXISBANK",
    "kotak": "KOTAKBANK", "kotak bank": "KOTAKBANK", "kotak mahindra": "KOTAKBANK",
    "sbi": "SBIN", "state bank": "SBIN", "state bank of india": "SBIN",
    "bajaj finance": "BAJFINANCE", "bajaj fin": "BAJFINANCE",
    "bajaj finserv": "BAJAJFINSV",
    "maruti": "MARUTI", "maruti suzuki": "MARUTI",
    "tata motors": "TATAMOTORS", "tatamotors": "TATAMOTORS",
    "tata steel": "TATASTEEL", "tatasteel": "TATASTEEL",
    "coal india": "COALINDIA", "coalindia": "COALINDIA", "coal indis": "COALINDIA",
    "coal ind": "COALINDIA", "coil india": "COALINDIA",
    "ongc": "ONGC", "oil and natural gas": "ONGC",
    "ntpc": "NTPC", "power grid": "POWERGRID",
    "sun pharma": "SUNPHARMA", "sunpharma": "SUNPHARMA", "sun pharmaceutical": "SUNPHARMA",
    "dr reddy": "DRREDDY", "dr reddys": "DRREDDY", "dr. reddy": "DRREDDY",
    "cipla": "CIPLA",
    "asian paints": "ASIANPAINT", "asianpaint": "ASIANPAINT",
    "hindustan unilever": "HINDUNILVR", "hul": "HINDUNILVR", "hindustan lever": "HINDUNILVR",
    "nestle": "NESTLEIND", "nestle india": "NESTLEIND",
    "titan": "TITAN", "titan company": "TITAN",
    "l&t": "LT", "larsen": "LT", "larsen and toubro": "LT", "larsen & toubro": "LT",
    "itc": "ITC",
    "ultratech": "ULTRACEMCO", "ultratech cement": "ULTRACEMCO",
    "tech mahindra": "TECHM", "techm": "TECHM",
    "adani ports": "ADANIPORTS", "adani port": "ADANIPORTS",
    "adani enterprises": "ADANIENT",
    "adani green": "ADANIGREEN",
    "adani power": "ADANIPOWER",
    "jsw steel": "JSWSTEEL", "jsw": "JSWSTEEL",
    "hero motocorp": "HEROMOTOCO", "hero": "HEROMOTOCO", "hero honda": "HEROMOTOCO",
    "bajaj auto": "BAJAJ-AUTO",
    "eicher motors": "EICHERMOT", "royal enfield": "EICHERMOT",
    "britannia": "BRITANNIA",
    "divis": "DIVISLAB", "divis lab": "DIVISLAB", "divis laboratories": "DIVISLAB",
    "hindalco": "HINDALCO", "hindustan copper": "HINDCOPPER",
    "vedanta": "VEDL",
    "bpcl": "BPCL", "bharat petroleum": "BPCL",
    "ioc": "IOC", "indian oil": "IOC",
    "hpcl": "HPCL", "hindustan petroleum": "HPCL",
    "grasim": "GRASIM",
    "shree cement": "SHREECEM",
    "sbi life": "SBILIFE",
    "hdfc life": "HDFCLIFE",
    "icici prudential": "ICICIPRULI",
    "apollo hospital": "APOLLOHOSP", "apollo hospitals": "APOLLOHOSP",
    "dmart": "DMART", "avenue supermarts": "DMART",
    "zomato": "ZOMATO",
    "paytm": "PAYTM", "one97": "PAYTM",
    "nykaa": "NYKAA", "fsg": "NYKAA",
    "irctc": "IRCTC",
    "irfc": "IRFC",
    "lic": "LICI", "life insurance corporation": "LICI",
    "muthoot": "MUTHOOTFIN", "muthoot finance": "MUTHOOTFIN",
    "pfc": "PFC", "power finance": "PFC",
    "rec": "RECLTD", "rural electrification": "RECLTD",
    "motherson": "MOTHERSON", "samvardhana motherson": "MOTHERSON",
}

def _extract_symbol_from_name(text: str) -> Optional[str]:
    """Match common company names (case-insensitive, fuzzy) to NSE tickers."""
    lower = text.lower()
    # Try longest match first to avoid "hdfc" matching before "hdfc bank"
    for name in sorted(_COMPANY_NAMES.keys(), key=len, reverse=True):
        if name in lower:
            return _COMPANY_NAMES[name]
    return None


# Maps intents to candidate tools
_INTENT_TOOLS: Dict[str, List[str]] = {
    "MARKET_ANALYSIS":        ["market_regime", "market_briefing"],
    "STOCK_SCANNING":         ["scanner_scan"],
    "TECHNICAL_ANALYSIS":     ["technical_score", "technical_setups"],
    "FUNDAMENTAL_ANALYSIS":   ["fundamentals_metrics", "fundamentals_quality"],
    "NEWS_ANALYSIS":          ["news_company"],
    "PORTFOLIO_ANALYSIS":     ["portfolio_overview", "portfolio_positions", "portfolio_context"],
    "HOLDING_REVIEW":         ["portfolio_positions", "portfolio_context", "portfolio_overview"],
    "TRADE_PLANNING":         ["portfolio_context", "decision_assess", "risk_size"],
    "RISK_ASSESSMENT":        ["risk_assess", "risk_profile", "portfolio_context"],
    "CAPITAL_ALLOCATION":     ["risk_size", "portfolio_overview", "portfolio_context"],
    "STRATEGY_ANALYSIS":      ["strategy_list"],
    "BACKTEST_ANALYSIS":      ["strategy_runs"],
    "JOURNAL_ANALYSIS":       ["journal_stats", "journal_ai_ctx"],
    "MONITORING_REQUEST":     [],
    "ALERT_CONFIGURATION":    [],
    "PORTFOLIO_ACTION":       [],
    "STOCK_RESEARCH":         ["technical_score", "fundamentals_metrics", "portfolio_context"],
    "GENERAL_QUESTION":       [],
    "CLARIFICATION_REQUIRED": [],
}


class Plan:
    def __init__(
        self,
        intent: str,
        tools: List[str],
        needs_confirm: bool,
        reason: str,
        symbol: Optional[str] = None,
        entry_price: Optional[float] = None,
        stop_loss: Optional[float] = None,
    ):
        self.intent = intent
        self.tools = tools
        self.needs_confirm = needs_confirm
        self.reason = reason
        self.symbol = symbol
        self.entry_price = entry_price
        self.stop_loss = stop_loss

    def to_dict(self) -> Dict[str, Any]:
        return {
            "intent": self.intent,
            "tools": self.tools,
            "needs_confirm": self.needs_confirm,
            "reason": self.reason,
            "symbol": self.symbol,
            "entry_price": self.entry_price,
            "stop_loss": self.stop_loss,
        }


def _extract_symbol(text: str) -> Optional[str]:
    """Extract the most likely ticker symbol from text.

    NSE symbols can be up to 10 characters (e.g. COALINDIA, HDFCBANK, RELIANCE).
    US symbols are 1-5 chars. We support both.
    """
    # Priority 1: explicit $TICKER
    for m in re.finditer(r'\$([A-Z]{1,10})\b', text):
        candidate = m.group(1)
        if candidate not in _STOPWORDS:
            return candidate
    # Priority 2: "ticker SYMBOL"
    for m in re.finditer(r'\bticker[:\s]+([A-Z]{1,10})\b', text):
        candidate = m.group(1)
        if candidate not in _STOPWORDS:
            return candidate
    # Priority 3: longer uppercase words first (more specific → less likely to be a stopword)
    # Sort candidates by length descending so RELIANCE beats I
    candidates = []
    for m in re.finditer(r'\b([A-Z]{2,10})\b', text):
        candidate = m.group(1)
        if candidate not in _STOPWORDS:
            candidates.append(candidate)
    if candidates:
        # Prefer longer matches (more likely to be a real ticker, less likely a word)
        candidates.sort(key=len, reverse=True)
        return candidates[0]
    # Priority 4: single uppercase letter (last resort, rarely a valid NSE symbol)
    for m in re.finditer(r'\b([A-Z])\b', text):
        candidate = m.group(1)
        if candidate not in _STOPWORDS:
            return candidate
    # Priority 5: company name dictionary (handles "Coal India", "Reliance", etc.)
    return _extract_symbol_from_name(text)


def _extract_price(text: str, keywords: List[str]) -> Optional[float]:
    """Extract a price value from text given keyword hints."""
    lower = text.lower()
    for kw in keywords:
        m = re.search(rf'{re.escape(kw)}[:\s@atof]{{0,5}}(\d+\.?\d*)', lower)
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                pass
    return None


def _resolve_symbol_from_history(history: List[Dict[str, Any]]) -> Optional[str]:
    """Check conversation history for a recently mentioned symbol."""
    for turn in reversed(history[-6:] if history else []):
        content = turn.get("content", "") if isinstance(turn, dict) else str(turn)
        sym = _extract_symbol(content)
        if sym:
            return sym
    return None


def build_plan(message: str, context: Dict[str, Any]) -> Plan:
    """
    Given a user message and conversation context, produce an execution Plan.
    Context may contain: history (list of prior turns), symbol, entry_price, stop_loss.
    """
    if needs_clarification(message):
        return Plan(
            intent="CLARIFICATION_REQUIRED",
            tools=[],
            needs_confirm=False,
            reason="Message too vague to route — ask for clarification.",
        )

    intent = classify(message)
    candidate_tools = _INTENT_TOOLS.get(intent, [])

    # Filter to tools that actually exist in registry
    valid_tools = [t for t in candidate_tools if t in TOOLS]

    # Symbol resolution: message -> history -> context
    symbol = _extract_symbol(message)
    history = context.get("history", []) if context else []
    if not symbol and history:
        symbol = _resolve_symbol_from_history(history)
    if not symbol and context:
        symbol = context.get("symbol")

    # If intent is GENERAL_QUESTION but a company/ticker was found, upgrade to STOCK_RESEARCH
    if intent == "GENERAL_QUESTION" and symbol:
        intent = "STOCK_RESEARCH"
        candidate_tools = _INTENT_TOOLS.get(intent, [])
        valid_tools = [t for t in candidate_tools if t in TOOLS]

    # Price extraction
    entry_price = _extract_price(message, ["entry", "buy", "at"])
    stop_loss = _extract_price(message, ["stop", "sl", "stop-loss", "stoploss", "stop loss"])
    if not entry_price and context:
        entry_price = context.get("entry_price")
    if not stop_loss and context:
        stop_loss = context.get("stop_loss")

    # Inject symbol-specific tools
    symbol_intents = {
        "STOCK_RESEARCH", "TRADE_PLANNING", "TECHNICAL_ANALYSIS",
        "FUNDAMENTAL_ANALYSIS", "NEWS_ANALYSIS", "RISK_ASSESSMENT",
    }
    if symbol and "technical_score" not in valid_tools and intent in symbol_intents:
        valid_tools = ["technical_score"] + valid_tools

    # portfolio_context for holdings-aware intents
    portfolio_intents = {
        "HOLDING_REVIEW", "PORTFOLIO_ANALYSIS", "TRADE_PLANNING",
        "RISK_ASSESSMENT", "CAPITAL_ALLOCATION", "STOCK_RESEARCH",
    }
    if intent in portfolio_intents and "portfolio_context" not in valid_tools:
        valid_tools = ["portfolio_context"] + valid_tools

    # Deduplicate while preserving order
    seen: set = set()
    deduped = []
    for t in valid_tools:
        if t not in seen:
            seen.add(t)
            deduped.append(t)
    valid_tools = deduped

    # HIGH_IMPACT gate
    needs_confirm = intent in {"PORTFOLIO_ACTION"}

    reason = _build_reason(intent, valid_tools, symbol)
    return Plan(
        intent=intent,
        tools=valid_tools,
        needs_confirm=needs_confirm,
        reason=reason,
        symbol=symbol,
        entry_price=entry_price,
        stop_loss=stop_loss,
    )


def _build_reason(intent: str, tools: List[str], symbol: Optional[str]) -> str:
    if not tools:
        return f"Intent: {intent}. No tools required - will answer directly."
    tool_list = ", ".join(tools[:4])
    suffix = f" for {symbol}" if symbol else ""
    return f"Intent: {intent}{suffix}. Will call: {tool_list}."
