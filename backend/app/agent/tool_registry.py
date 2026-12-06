"""Tool Registry — wires all Phase 1-10 engines to the agent."""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional

_CACHE: Dict[str, tuple] = {}
_TTL = 30.0


def _cached(key: str, fn: Callable[[], Any]) -> Any:
    entry = _CACHE.get(key)
    if entry and (time.monotonic() - entry[0]) < _TTL:
        return entry[1]
    result = fn()
    _CACHE[key] = (time.monotonic(), result)
    return result

def _to_primitive(obj, _depth=0):
    """Recursively convert any object to JSON-safe primitives."""
    if _depth > 6:
        return str(obj)
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    # Decimal → float
    try:
        from decimal import Decimal
        if isinstance(obj, Decimal):
            return float(obj)
    except ImportError:
        pass
    if isinstance(obj, dict):
        return {k: _to_primitive(v, _depth+1) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_primitive(i, _depth+1) for i in obj]
    # dataclass / namedtuple / plain object with __dict__
    if hasattr(obj, "__dict__"):
        return {k: _to_primitive(v, _depth+1) for k, v in obj.__dict__.items()
                if not k.startswith("_")}
    # Enum
    if hasattr(obj, "value"):
        return _to_primitive(obj.value, _depth+1)
    return str(obj)



class Tool:
    def __init__(self, name, description, permission, fn, required_params=None, cacheable=True):
        self.name = name
        self.description = description
        self.permission = permission
        self.fn = fn
        self.required_params = required_params or []
        self.cacheable = cacheable

    def run(self, **kwargs):
        if self.cacheable:
            cache_key = self.name + ":" + ":".join(f"{k}={v}" for k, v in sorted(kwargs.items()))
            return _cached(cache_key, lambda: self.fn(**kwargs))
        return self.fn(**kwargs)


def _get_db_session():
    from app.db.session import get_session_factory
    factory = get_session_factory()
    return factory()


def _market_regime(**kw):
    from app.services.market_service import MarketService
    try:
        overview = MarketService().build_overview(include_breadth=False)
        regime = getattr(overview, "regime", None)
        if regime is None:
            return {"regime": "Unknown", "label": "Data unavailable", "confidence": None}
        raw_evidence = getattr(regime, "evidence", [])
        evidence = [str(e) for e in raw_evidence[:5]] if isinstance(raw_evidence, (list, tuple)) else []
        raw_components = getattr(regime, "components", [])
        components = [{
            "key": str(getattr(c, "key", "")),
            "label": str(getattr(c, "label", "")),
            "score": getattr(c, "score", None),
            "detail": str(getattr(c, "detail", "")),
            "available": bool(getattr(c, "available", True)),
        } for c in (raw_components or [])]
        conf = getattr(regime, "confidence", None)
        return {
            "regime": str(getattr(regime, "classification", getattr(regime, "regime", "Unknown"))),
            "label": str(getattr(regime, "label", "")),
            "confidence": float(conf) if conf is not None else None,
            "posture": str(getattr(regime, "posture", "")),
            "posture_label": str(getattr(regime, "posture_label", "")),
            "posture_detail": str(getattr(regime, "posture_detail", "")),
            "evidence": evidence,
            "components": components,
            "limitations": [str(x) for x in getattr(regime, "limitations", [])],
        }
    except Exception as e:
        return {"regime": "Unknown", "label": "Error retrieving regime", "error": str(e)}


def _market_briefing(**kw):
    from app.services.market_service import MarketService
    try:
        overview = MarketService().build_overview(include_breadth=True)
        regime = getattr(overview, "regime", None)
        raw_indices = getattr(overview, "indices", []) or []
        indices = [{
            "symbol": str(getattr(idx, "symbol", "")),
            "name": str(getattr(idx, "name", "")),
            "price": getattr(idx, "price", None),
            "change_pct": getattr(idx, "change_pct", None),
        } for idx in raw_indices]
        raw_sectors = getattr(overview, "sectors", []) or []
        sectors = [{
            "name": str(getattr(s, "name", "")),
            "change_pct": getattr(s, "change_pct", None),
        } for s in raw_sectors]
        breadth = getattr(overview, "breadth", None)
        breadth_data = None
        if breadth is not None:
            breadth_data = {
                "advancing": getattr(breadth, "advancing", None),
                "declining": getattr(breadth, "declining", None),
                "new_highs": getattr(breadth, "new_highs", None),
                "new_lows": getattr(breadth, "new_lows", None),
                "above_200ma_pct": getattr(breadth, "above_200ma_pct", None),
            }
        raw_events = getattr(overview, "events", []) or []
        events = [str(e) for e in raw_events[:5]]
        regime_summary = "Unknown"
        regime_label = ""
        if regime is not None:
            regime_summary = str(getattr(regime, "classification", getattr(regime, "regime", "Unknown")))
            regime_label = str(getattr(regime, "label", ""))
        return {
            "regime": regime_summary,
            "regime_label": regime_label,
            "indices": indices,
            "sectors": sectors,
            "breadth": breadth_data,
            "events": events,
            "as_of": str(getattr(overview, "as_of", "")),
            "summary": f"Market: {regime_summary} | Indices: {len(indices)} | Sectors: {len(sectors)}",
        }
    except Exception as e:
        return {"regime": "Unknown", "indices": [], "sectors": [], "breadth": None,
                "events": [], "as_of": "", "summary": "Market briefing unavailable", "error": str(e)}


def _sector_data(**kw):
    from app.services.market_service import MarketService
    overview = MarketService().build_overview(include_breadth=False)
    sectors = getattr(overview, "sectors", [])
    return {"sectors": [{"name": getattr(s, "name", ""), "change_pct": getattr(s, "change_pct", 0)} for s in sectors]}


def _scanner_scan(profile="momentum", **kw):
    from app.services.scanner_service import ScannerService
    try:
        result = ScannerService().run_scan(profile=profile)
        raw = getattr(result, "candidates", [])[:10]
        return _to_primitive({"results": raw, "profile": profile, "count": len(raw)})
    except Exception as e:
        return {"results": [], "profile": profile, "error": str(e)}


def _scanner_profiles(**kw):
    return {"profiles": ["momentum", "value", "breakout", "reversal", "growth"]}


def _technical_score(symbol, **kw):
    from app.services.technical_service import TechnicalService
    result = TechnicalService().get_technical_score(symbol)
    return result if isinstance(result, dict) else {"symbol": symbol, "score": str(result)}


def _technical_setups(symbol, **kw):
    from app.services.technical_service import TechnicalService
    result = TechnicalService().detect_swing_setups(symbol)
    return result if isinstance(result, dict) else {"symbol": symbol, "setups": str(result)}


def _technical_chart(symbol, **kw):
    from app.services.technical_service import TechnicalService
    try:
        result = TechnicalService().get_full_technical_report(symbol)
        if result is None:
            return {"symbol": symbol, "error": "No data returned from technical service"}
        if isinstance(result, dict):
            return _to_primitive({"symbol": symbol, **result})
        raw = getattr(result, "__dict__", None)
        if raw:
            return _to_primitive({"symbol": symbol, **raw})
        return _to_primitive({"symbol": symbol, "report": result})
    except Exception as e:
        return {"symbol": symbol, "error": f"Technical chart error: {e}"}


def _fundamentals_metrics(symbol, **kw):
    from app.services.fundamental_service import FundamentalService
    result = FundamentalService().get_fundamental_metrics(symbol)
    return result if isinstance(result, dict) else getattr(result, "__dict__", {"symbol": symbol})


def _fundamentals_quality(symbol, **kw):
    from app.services.fundamental_service import FundamentalService
    result = FundamentalService().assess_company_quality(symbol)
    return result if isinstance(result, dict) else getattr(result, "__dict__", {"symbol": symbol})


def _news_company(symbol, **kw):
    from app.services.news_service import NewsService
    result = NewsService().get_company_news(symbol)
    return result if isinstance(result, dict) else {"symbol": symbol, "news": "retrieved"}


def _news_sector(sector="technology", **kw):
    from app.services.news_service import NewsService
    result = NewsService().get_sector_news(sector)
    return result if isinstance(result, dict) else {"sector": sector, "news": "retrieved"}


def _portfolio_overview(**kw):
    from app.services.portfolio_service import PortfolioService
    result = PortfolioService().overview()
    raw = result if isinstance(result, dict) else getattr(result, "__dict__", {})
    return _to_primitive(raw)


def _portfolio_positions(**kw):
    from app.services.portfolio_service import PortfolioService
    positions = PortfolioService().open_positions()
    try:
        return _to_primitive({"positions": list(positions)})
    except Exception:
        return {"positions": []}


def _portfolio_analytics(**kw):
    from app.services.portfolio_service import PortfolioService
    result = PortfolioService().analytics()
    raw = result if isinstance(result, dict) else getattr(result, "__dict__", {"analytics": "retrieved"})
    return _to_primitive(raw)


def _portfolio_context(**kw):
    from app.services.portfolio_service import PortfolioService
    result = PortfolioService().ai_context()
    raw = result if isinstance(result, dict) else getattr(result, "__dict__", {"context": "retrieved"})
    return _to_primitive(raw)


def _risk_profile(**kw):
    from app.services.risk_service import RiskService
    profile, _ = RiskService().get_profile()
    return _to_primitive(profile if isinstance(profile, dict) else getattr(profile, "__dict__", {"profile": str(profile)}))


def _risk_assess(symbol, **kw):
    from app.services.risk_service import RiskService
    entry_price = kw.get("entry_price") or kw.get("entry") or 0
    stop_loss = kw.get("stop_loss") or kw.get("stop") or 0
    quantity = kw.get("quantity", 1) or 1
    missing = []
    if not entry_price or float(entry_price) <= 0:
        missing.append("entry_price")
    if not stop_loss or float(stop_loss) <= 0:
        missing.append("stop_loss")
    if missing:
        return {
            "symbol": symbol,
            "error": (f"Cannot assess risk: missing {missing}. "
                      "Please provide entry price and stop-loss price."),
            "inputs_received": {"entry_price": entry_price, "stop_loss": stop_loss},
        }
    entry_f = float(entry_price)
    stop_f = float(stop_loss)
    if entry_f == stop_f:
        return {"symbol": symbol, "error": "Entry and stop-loss are identical — no risk defined."}
    try:
        result = RiskService().assess_trade(symbol=symbol, entry_price=entry_f, stop_loss=stop_f, quantity=int(quantity))
        out = result if isinstance(result, dict) else getattr(result, "__dict__", {"symbol": symbol})
        return _to_primitive(out)
    except Exception as e:
        return {"symbol": symbol, "error": f"Risk assessment failed: {e}"}


def _risk_size(symbol, entry=0, stop=0, **kw):
    from app.services.risk_service import RiskService
    entry_f = float(entry) if entry else 0.0
    stop_f = float(stop) if stop else 0.0
    missing = []
    if entry_f <= 0:
        missing.append("entry price")
    if stop_f <= 0:
        missing.append("stop-loss price")
    if missing:
        return {
            "symbol": symbol,
            "error": (f"Cannot size position: missing {', '.join(missing)}. "
                      "Please provide entry and stop-loss prices (e.g. entry: 150, stop: 145)."),
            "inputs_received": {"entry": entry_f, "stop": stop_f},
        }
    if entry_f == stop_f:
        return {"symbol": symbol, "error": "Entry and stop-loss are identical — cannot calculate risk per share."}
    try:
        result = RiskService().size_position(symbol=symbol, entry_price=entry_f, stop_loss=stop_f)
        out = result if isinstance(result, dict) else getattr(result, "__dict__", {"symbol": symbol})
        return _to_primitive(out)
    except Exception as e:
        return {"symbol": symbol, "error": f"Position sizing failed: {e}"}


def _decision_profile(**kw):
    try:
        from app.services.risk_service import RiskService
        profile, metadata = RiskService().get_profile()
        if profile is None:
            return {"profile": "default", "risk_tolerance": "moderate", "source": "fallback"}
        raw = profile if isinstance(profile, dict) else getattr(profile, "__dict__", {})
        result = _to_primitive(raw)
        result["source"] = "database"
        return result
    except Exception as e:
        try:
            from app.services.decision_service import DecisionService
            profile = DecisionService().get_decision_profile()
            if profile:
                raw = profile if isinstance(profile, dict) else getattr(profile, "__dict__", {})
                result = _to_primitive(raw)
                result["source"] = "decision_service"
                return result
        except Exception:
            pass
        return {"profile": "default", "risk_tolerance": "moderate", "source": "fallback", "error": str(e)}


def _decision_assess(symbol, **kw):
    from app.services.decision_service import DecisionService
    result = DecisionService().make_trade_decision(symbol)
    return result if isinstance(result, dict) else getattr(result, "__dict__", {"symbol": symbol})


def _strategy_list(**kw):
    db = _get_db_session()
    try:
        from app.models.strategy import Strategy
        from sqlalchemy import select
        rows = db.execute(select(Strategy).limit(20)).scalars().all()
        return {"strategies": [{"id": r.id, "name": r.name} for r in rows]}
    except Exception:
        return {"strategies": []}
    finally:
        db.close()


def _strategy_runs(strategy_id=0, **kw):
    db = _get_db_session()
    try:
        from app.models.strategy import BacktestRun
        from sqlalchemy import select
        rows = db.execute(
            select(BacktestRun).where(BacktestRun.strategy_id == strategy_id).limit(10)
        ).scalars().all()
        return {"runs": [{"id": r.id, "sharpe": getattr(r, "sharpe", None)} for r in rows]}
    except Exception:
        return {"runs": []}
    finally:
        db.close()


def _journal_stats(**kw):
    db = _get_db_session()
    try:
        from app.services.journal_service import get_stats
        result = get_stats(db)
        return result if isinstance(result, dict) else getattr(result, "__dict__", {})
    except Exception as e:
        return {"win_rate": "N/A", "avg_r_multiple": "N/A", "error": str(e)}
    finally:
        db.close()


def _journal_patterns(**kw):
    db = _get_db_session()
    try:
        from app.services.journal_service import list_patterns
        patterns = list_patterns(db) or []
        return {"patterns": [p.__dict__ if hasattr(p, "__dict__") else str(p) for p in patterns[:5]]}
    except Exception as e:
        return {"patterns": [], "error": str(e)}
    finally:
        db.close()


def _journal_knowledge_base(**kw):
    db = _get_db_session()
    try:
        from app.services.journal_service import get_knowledge_base
        result = get_knowledge_base(db)
        return result if isinstance(result, dict) else {"lessons": []}
    except Exception as e:
        return {"lessons": [], "error": str(e)}
    finally:
        db.close()


def _journal_ai_context(**kw):
    db = _get_db_session()
    try:
        from app.services.journal_service import get_ai_context
        result = get_ai_context(db)
        return result if isinstance(result, dict) else {"summary": str(result)}
    except Exception as e:
        return {"summary": "Journal context unavailable.", "error": str(e)}
    finally:
        db.close()


TOOLS: Dict[str, Tool] = {}


def _reg(tool):
    TOOLS[tool.name] = tool


_reg(Tool("market_regime",        "Current market regime and trend",              "READ", _market_regime))
_reg(Tool("market_briefing",      "Daily market briefing summary",                "READ", _market_briefing))
_reg(Tool("sector_data",          "Sector performance and rotation data",         "READ", _sector_data))
_reg(Tool("scanner_scan",         "Run a stock scan with a named profile",        "READ", _scanner_scan,         ["profile"]))
_reg(Tool("scanner_profiles",     "List available scanner profiles",              "READ", _scanner_profiles))
_reg(Tool("technical_score",      "Technical score for a symbol",                 "READ", _technical_score,      ["symbol"]))
_reg(Tool("technical_setups",     "Detected chart setups for a symbol",           "READ", _technical_setups,     ["symbol"]))
_reg(Tool("technical_chart",      "Full technical report for a symbol",           "READ", _technical_chart,      ["symbol"]))
_reg(Tool("fundamentals_metrics", "Key fundamental metrics for a symbol",         "READ", _fundamentals_metrics, ["symbol"]))
_reg(Tool("fundamentals_quality", "Quality score for a symbol",                   "READ", _fundamentals_quality, ["symbol"]))
_reg(Tool("news_company",         "Recent news for a company",                    "READ", _news_company,         ["symbol"]))
_reg(Tool("news_sector",          "Recent news for a market sector",              "READ", _news_sector))
_reg(Tool("portfolio_overview",   "Portfolio overview: capital and P&L",          "READ", _portfolio_overview))
_reg(Tool("portfolio_positions",  "All open positions",                           "READ", _portfolio_positions))
_reg(Tool("portfolio_analytics",  "Portfolio performance analytics",              "READ", _portfolio_analytics))
_reg(Tool("portfolio_context",    "Portfolio AI context for decisions",           "READ", _portfolio_context))
_reg(Tool("risk_profile",         "Current risk profile settings",                "READ", _risk_profile))
_reg(Tool("risk_assess",          "Risk assessment for a symbol",                 "READ", _risk_assess,          ["symbol"]))
_reg(Tool("risk_size",            "Position size calculation",                    "READ", _risk_size,            ["symbol", "entry", "stop"]))
_reg(Tool("decision_profile",     "Current decision profile",                     "READ", _decision_profile))
_reg(Tool("decision_assess",      "Full trade decision for a symbol",             "READ", _decision_assess,      ["symbol"]))
_reg(Tool("strategy_list",        "List all saved strategies",                    "READ", _strategy_list))
_reg(Tool("strategy_runs",        "Backtest runs for a strategy",                 "READ", _strategy_runs,        ["strategy_id"]))
_reg(Tool("journal_stats",        "Journal performance statistics",               "READ", _journal_stats,        cacheable=False))
_reg(Tool("journal_patterns",     "Behaviour patterns from journal",              "READ", _journal_patterns,     cacheable=False))
_reg(Tool("journal_kb",           "Knowledge base from journal",                  "READ", _journal_knowledge_base, cacheable=False))
_reg(Tool("journal_ai_ctx",       "AI context summary from journal",              "READ", _journal_ai_context,   cacheable=False))


def get_tool(name: str):
    return TOOLS.get(name)


def list_tools(permission=None):
    if permission:
        return [n for n, t in TOOLS.items() if t.permission == permission]
    return list(TOOLS.keys())
