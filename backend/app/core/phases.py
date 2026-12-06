"""The product roadmap as data.

This is the single source of truth for what is actually built.  The dashboard
reads it so placeholder modules can state honestly that they are not
implemented yet, instead of showing invented numbers.
"""

from typing import Dict, List, Literal, TypedDict

PhaseStatus = Literal["implemented", "planned"]


class Phase(TypedDict):
    number: int
    key: str
    title: str
    status: PhaseStatus
    capabilities: List[str]


PHASES: List[Phase] = [
    {
        "number": 1,
        "key": "foundation",
        "title": "Foundation & Architecture",
        "status": "implemented",
        "capabilities": [
            "Project structure",
            "Frontend and backend applications",
            "Database, ORM and migration framework",
            "Design system and dashboard shell",
            "Health checks and configuration",
        ],
    },
    {
        "number": 2,
        "key": "market-intelligence",
        "title": "Market Intelligence",
        "status": "implemented",
        "capabilities": [
            "Indian market indices",
            "Market regime detection",
            "Market breadth",
            "Sector performance",
            "Volatility",
        ],
    },
    {
        "number": 3,
        "key": "scanner",
        "title": "Stock Universe & Scanner",
        "status": "implemented",
        "capabilities": [
            "Stock universe",
            "Liquidity and volume filtering",
            "Relative strength",
            "Breakout and pullback detection",
            "Candidate ranking",
        ],
    },
    {
        "number": 4,
        "key": "technical",
        "title": "Technical Analysis Engine",
        "status": "implemented",
        "capabilities": [
            "Candlestick charts",
            "EMA, RSI, MACD, ATR",
            "Volume and relative volume",
            "Support and resistance",
            "Trend structure and setup detection",
        ],
    },
    {
        "number": 5,
        "key": "fundamental-news",
        "title": "Fundamental & News Intelligence",
        "status": "implemented",
        "capabilities": [
            "Financial statements, metrics and multi-period trends",
            "Company quality score and financial red flags",
            "Valuation multiples with peer and historical context",
            "News impact analysis with duplicate event grouping",
            "Dated corporate events (earnings, dividends, splits)",
            "Combined technical, fundamental and news research report",
        ],
    },
    {
        "number": 6,
        "key": "ai-research",
        "title": "AI Trade Decision Engine",
        "status": "implemented",
        "capabilities": [
            "AI market, technical and news analysts",
            "Trade thesis generation",
            "Bullish, bearish and devil's advocate reasoning",
            "Setup scoring and decision classification",
        ],
    },
    {
        "number": 7,
        "key": "risk",
        "title": "Risk Management",
        "status": "implemented",
        "capabilities": [
            "Position sizing",
            "Stop-loss calculation",
            "Risk/reward and capital allocation",
            "Portfolio risk and exposure limits",
        ],
    },
    {
        "number": 8,
        "key": "portfolio",
        "title": "Portfolio & Trade Management",
        "status": "implemented",
        "capabilities": [
            "Paper trading",
            "Active trades and position tracking",
            "P&L, stop-loss and target tracking",
            "Trade exit analysis",
        ],
    },
    {
        "number": 9,
        "key": "strategy-lab",
        "title": "Strategy Lab & Backtesting",
        "status": "implemented",
        "capabilities": [
            "Strategy builder with visual rule editor",
            "Event-driven backtesting engine (no look-ahead bias)",
            "25+ performance metrics: CAGR, Sharpe, Sortino, Calmar, max drawdown",
            "Equity curve, benchmark comparison, MAE/MFE per trade",
            "Strategy comparison and experiment management",
            "AI research assistant (interprets pre-computed results only)",
        ],
    },
    {
        "number": 10,
        "key": "journal",
        "title": "AI Trading Journal & Intelligence",
        "status": "implemented",
        "capabilities": [
            "Trading journal and trade reviews",
            "Performance analysis",
            "Mistake and behaviour pattern detection",
            "Personalised insights",
        ],
    },
    {
        "number": 11,
        "key": "agent",
        "title": "AI Agent",
        "status": "implemented",
        "capabilities": [
            "Autonomous 8-step orchestration (Understand -> Plan -> Select -> Execute -> Validate -> Critique -> Synthesise -> Respond)",
            "27 specialised tools across market, technical, fundamental, portfolio and risk domains",
            "Parallel tool execution with ThreadPoolExecutor",
            "Persistent multi-turn conversations with full history",
            "Natural language interface to the entire SwingPilot platform",
        ],
    },
]

PHASES_BY_KEY: Dict[str, Phase] = {p["key"]: p for p in PHASES}


def implemented_phases() -> List[Phase]:
    return [p for p in PHASES if p["status"] == "implemented"]
