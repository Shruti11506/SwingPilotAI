"""Model package.

Importing every model here guarantees Alembic autogenerate sees the full
metadata.
"""

from app.db.base import Base
from app.models.market import MarketSnapshot
from app.models.scanner import (
    CandidateMark,
    ScanResultRow,
    ScanRun,
    Stock,
    Watchlist,
    WatchlistItem,
)
from app.models.system import AppSetting, SystemEvent
from app.models.risk import (
    ClosedTradeRecord,
    EquitySnapshot,
    PortfolioPosition,
    RiskAssessmentRecord,
    RiskProfileRecord,
)
from app.models.strategy_lab import (
    Strategy,
    StrategyRule,
    BacktestRun,
    BacktestTrade,
    BacktestEquityCurve,
    StrategyExperiment,
)
from app.models.journal import (
    EntryTagLink,
    JournalEntry,
    JournalInsight,
    MistakePattern,
    TradeTag,
)

from app.models.portfolio import (
    Portfolio,
    PortfolioLedgerEntry,
    PortfolioSnapshotRecord,
    StopHistoryRecord,
    TargetHistoryRecord,
    TradeEntryRecord,
    TradeEventRecord,
    TradeExitRecord,
    TradeJournalRecord,
    TradePositionRecord,
)
from app.models.user import User  # noqa: F401

__all__ = [
    "Base",
    "AppSetting",
    "SystemEvent",
    "MarketSnapshot",
    "Stock",
    "Watchlist",
    "WatchlistItem",
    "CandidateMark",
    "ScanRun",
    "ScanResultRow",
    "RiskProfileRecord",
    "PortfolioPosition",
    "ClosedTradeRecord",
    "EquitySnapshot",
    "RiskAssessmentRecord",
    "Portfolio",
    "PortfolioLedgerEntry",
    "TradePositionRecord",
    "TradeEntryRecord",
    "TradeExitRecord",
    "TradeEventRecord",
    "StopHistoryRecord",
    "TargetHistoryRecord",
    "TradeJournalRecord",
    "PortfolioSnapshotRecord",
    "Strategy",
    "StrategyRule",
    "BacktestRun",
    "BacktestTrade",
    "BacktestEquityCurve",
    "StrategyExperiment",
    "EntryTagLink",
    "JournalEntry",
    "JournalInsight",
    "MistakePattern",
    "TradeTag",
    "User",
]
from app.models.agent import AgentConversation, AgentMessage, AgentMonitoringTask  # noqa: F401
