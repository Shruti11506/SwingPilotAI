"""Intent classification for SwingPilot AI Agent."""

from __future__ import annotations

import re
from typing import List, Tuple

# 19 intent categories
INTENTS = [
    "GENERAL_QUESTION",
    "MARKET_ANALYSIS",
    "STOCK_RESEARCH",
    "STOCK_SCANNING",
    "TECHNICAL_ANALYSIS",
    "FUNDAMENTAL_ANALYSIS",
    "NEWS_ANALYSIS",
    "PORTFOLIO_ANALYSIS",
    "HOLDING_REVIEW",
    "TRADE_PLANNING",
    "RISK_ASSESSMENT",
    "CAPITAL_ALLOCATION",
    "STRATEGY_ANALYSIS",
    "BACKTEST_ANALYSIS",
    "JOURNAL_ANALYSIS",
    "MONITORING_REQUEST",
    "ALERT_CONFIGURATION",
    "PORTFOLIO_ACTION",
    "CLARIFICATION_REQUIRED",
]

# Keyword patterns -> intent, ordered most-specific to least-specific.
# A message matches the FIRST pattern that fires.
_PATTERNS: List[Tuple[str, str]] = [
    # GREETING — casual hellos, farewells, thanks
    (
        r'^\s*(hi|hello|hey|howdy|good (?:morning|evening|afternoon|night)'
        r'|thanks|thank you|bye|goodbye|great|awesome|ok|okay|sure|got it|perfect)\s*[!?.]*\s*$',
        "GENERAL_QUESTION",
    ),

    # PORTFOLIO_ACTION: explicit trade execution only
    (
        r'\b(place (?:a )?(?:buy|sell)|execute (?:a )?trade|submit order'
        r'|add (?:to )?position|exit (?:my )?position|close (?:my )?position'
        r'|update (?:my )?stop|update (?:my )?target'
        r'|buy \d+ shares|sell \d+ shares|buy \d+ lots|sell \d+ lots)\b',
        "PORTFOLIO_ACTION",
    ),

    # RISK_ASSESSMENT — before HOLDING_REVIEW to avoid "my risk" hitting holding
    (
        r'\b(risk assess|risk profile|risk (?:on|reward|ratio)|drawdown'
        r'|loss limit|var\b|exposure|my risk|position risk'
        r'|assess (?:the )?risk|what is (?:my|the) risk)\b',
        "RISK_ASSESSMENT",
    ),

    # MARKET_ANALYSIS
    (
        r'\b(market regime|market brief|market condition|how is the market'
        r'|market outlook|indices|spy level|nasdaq|dow jones|market overview)\b',
        "MARKET_ANALYSIS",
    ),

    # STOCK_SCANNING — swing trading opportunities triggers this
    # Note: multi-word phrases like "swing trading" use \b only at the START
    # (not at end of group) to avoid boundary mismatch mid-phrase.
    (
        r'(?:\b(?:scan|screener|find stocks|stock screen|criteria|filter stocks'
        r'|momentum stocks|breakout stocks)\b'
        r'|\bswing trading\b|\btrading opportunit|\bfind (?:potential )?(?:swing|stock))',
        "STOCK_SCANNING",
    ),

    # CAPITAL_ALLOCATION — before HOLDING_REVIEW/TRADE_PLANNING to catch sizing
    (
        r'\b(allocate|capital allocation|how much to invest|position size|position sizing'
        r'|how many shares|lot size|sizing|size position|size my position|size the position'
        r'|calculate (?:my )?position|position calculation)\b',
        "CAPITAL_ALLOCATION",
    ),

    # PORTFOLIO_ANALYSIS — money/cash availability BEFORE HOLDING_REVIEW
    # so "how much money do I have" routes here not to HOLDING_REVIEW's "do i have"
    (
        r'\b(portfolio overview|portfolio performance|portfolio analytics'
        r'|how is my portfolio|my portfolio|show (?:my )?portfolio|open my portfolio'
        r'|my account|my p&l|portfolio value|total (?:portfolio|investment|equity)'
        r'|current portfolio value|my (?:total |current )?(?:investment|equity|balance)'
        r'|profit or loss|show my total|my total investment'
        r'|how much (?:money|cash|funds) (?:do i have|is available|have i got|do i have available)'
        r'|available (?:cash|funds|balance)'
        r'|unrealized (?:profit|loss|p&l|pnl)'
        r'|(?:my |current )?unrealized)\b',
        "PORTFOLIO_ANALYSIS",
    ),

    # HOLDING_REVIEW — explicit ownership questions (after PORTFOLIO_ANALYSIS cash checks)
    (
        r'\b(do i (?:own|hold)|my (?:position|holding) in'
        r'|am i (?:long|short)|show my (?:position|holding)'
        r'|open position|check my holding'
        r'|my .* holding|my .* position)\b'
        r'|(?:analyse|analyze) my .* holding',
        "HOLDING_REVIEW",
    ),

    # TECHNICAL_ANALYSIS — chart levels, indicators
    # Place BEFORE TRADE_PLANNING so "exit levels" routes here not to "exit plan"
    (
        r'\b(technical|indicator|rsi|macd|moving average|chart pattern'
        r'|support|resistance|momentum|setup|bollinger|atr|volume profile'
        r'|current trend|price trend|exit level|breakout level|possible exit)\b',
        "TECHNICAL_ANALYSIS",
    ),

    # TRADE_PLANNING — trading plans, hold/sell decisions
    (
        r'\b(trade plan|entry plan|exit plan|when to buy|when to sell'
        r'|position plan|should i (?:buy|sell|enter|exit|continue holding|hold)'
        r'|trading plan|my trading plans|open (?:my )?trading plans'
        r'|take me to (?:my )?trading)\b',
        "TRADE_PLANNING",
    ),

    # FUNDAMENTAL_ANALYSIS
    (
        r'\b(fundamental|earnings|revenue|pe ratio|eps|cash flow'
        r'|balance sheet|income statement|valuation|margin|debt|ebitda)\b',
        "FUNDAMENTAL_ANALYSIS",
    ),

    # NEWS_ANALYSIS
    (
        r'\b(news|headline|catalyst|event|announcement|press release'
        r'|earnings report|filing|8-k|10-q)\b',
        "NEWS_ANALYSIS",
    ),

    # STRATEGY_ANALYSIS — saved strategies and trading plans list
    (
        r'\b(strategy|backtest result|strategy performance|compare strategies'
        r'|my strategies|saved strategy|my (?:saved )?trading plans|show my (?:saved )?(?:strategies|plans))\b',
        "STRATEGY_ANALYSIS",
    ),

    # BACKTEST_ANALYSIS
    (
        r'\b(backtest|historical simulation|tested|run a test|test a strategy)\b',
        "BACKTEST_ANALYSIS",
    ),

    # JOURNAL_ANALYSIS
    (
        r'\b(journal|trade log|lesson|mistake pattern|knowledge base'
        r'|my trades|past trades|trade history)\b',
        "JOURNAL_ANALYSIS",
    ),

    # MONITORING_REQUEST — watchlist, alerts, monitoring
    (
        r'\b(monitor|watchlist|notify me|set alert|price alert|alert me when'
        r'|open (?:my )?watchlist|show (?:my )?watchlist|my watchlist'
        r'|show (?:my )?alerts|my alerts|open (?:my )?alerts)\b',
        "MONITORING_REQUEST",
    ),

    # ALERT_CONFIGURATION
    (
        r'\b(configure alert|create alert|alert settings|notification settings)\b',
        "ALERT_CONFIGURATION",
    ),

    # SECTOR — subset of market
    (
        r'\b(sector|sector performance|sector rotation|leading sector|lagging sector)\b',
        "MARKET_ANALYSIS",
    ),

    # STOCK_RESEARCH — broad "tell me about" or company name mentions
    (
        r'\b(research|analyze|analyse|tell me about|look up|overview of|report on'
        r'|stock research|whats the update|any update|give me update'
        r'|what about|how about|info on|details on)\b',
        "STOCK_RESEARCH",
    ),

    # STOCK_RESEARCH — company name in the message (coal india, reliance, tcs, etc.)
    # This catches "Coal India", "coal indis", "what about reliance" style queries
    (
        r'(?i)\b(reliance|infosys|wipro|hdfcbank|hdfc bank|icicibank|icici bank'
        r'|axisbank|axis bank|kotakbank|kotak|sbin|state bank|tata motors|tatamotors'
        r'|tata steel|tatasteel|coal india|coalindia|coal ind|ongc|ntpc|powergrid'
        r'|sunpharma|sun pharma|dr reddy|cipla|asian paints|asianpaint|hindustan unilever'
        r'|hul|nestle|titan|larsen|l&t|itc|ultratech|tech mahindra|techm'
        r'|adani|jsw steel|hero motocorp|bajaj auto|eicher|britannia|divis|hindalco'
        r'|vedanta|bpcl|ioc|hpcl|grasim|zomato|paytm|nykaa|irctc|lic|muthoot'
        r'|dmart|apollo hospital|sbi life|hdfc life|bajaj finance|bajaj finserv)\b',
        "STOCK_RESEARCH",
    ),
]


def classify(message: str) -> str:
    """Return the most likely intent string for a user message."""
    lower = message.lower()
    for pattern, intent in _PATTERNS:
        if re.search(pattern, lower):
            return intent
    return "GENERAL_QUESTION"


def needs_clarification(message: str) -> bool:
    """Return True if the message is too vague to route confidently.

    Rules:
    - Single character or empty → clarify
    - Pure filler with no content (just "what?", "how?", "help") → clarify
    - Everything else (including short stock names like "reliance", "tcs") → route normally
    """
    stripped = message.strip()
    # Empty or single char
    if len(stripped) <= 1:
        return True
    # Pure vague one-word questions with no content
    vague = r'^\s*(what|how|why|help|explain|huh|ok|okay|yes|no|hi|hello|hey)\s*\??\s*$'
    if re.match(vague, stripped.lower()):
        return False  # Route as GENERAL_QUESTION, not clarification
    # Truly empty questions: "?" or "??"
    if re.match(r'^\?+$', stripped):
        return True
    return False
