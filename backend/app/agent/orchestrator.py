"""
Orchestrator — main agent loop.

UNDERSTAND → PLAN → SELECT TOOLS → EXECUTE → VALIDATE → CRITIQUE → SYNTHESIZE → RESPOND
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from app.agent.intent import classify
from app.agent.planner import build_plan
from app.agent.executor import execute_plan, ToolCall
from app.agent.critic import critique, PASS, CAUTION, FAIL


# ---------------------------------------------------------------------------
# Synthesizer
# ---------------------------------------------------------------------------

def _synthesize(
    message: str,
    intent: str,
    tool_calls: List[ToolCall],
    critic_result: Any,
    context: Dict[str, Any],
) -> str:
    """
    Combine tool results into a coherent, grounded response.
    Pure-Python — no LLM call, structured template synthesis.
    """
    parts: List[str] = []

    # Confidence preamble
    if critic_result.verdict == CAUTION:
        parts.append(
            "⚠️ **Note**: Some data sources were unavailable — "
            "the answer below may be incomplete."
        )
    elif critic_result.verdict == FAIL:
        parts.append(
            "⚠️ **Data unavailable**: Most tools failed to retrieve data. "
            "Showing what I could gather; please verify independently."
        )

    # Collect successful results
    results: Dict[str, Any] = {}
    for tc in tool_calls:
        if tc.result is not None:
            results[tc.tool_name] = tc.result

    if not results and not tool_calls:
        # Direct answer (no tools needed)
        return _direct_answer(message, intent, context)

    if not results:
        # Check if failure was due to missing symbol (most common cause)
        all_errors = [tc.error or "" for tc in tool_calls]
        symbol_missing = all(
            "Missing required params" in e and "symbol" in e
            for e in all_errors if e
        )
        if symbol_missing or not tool_calls:
            return (
                "Which stock would you like me to look at? "
                "Please include a ticker symbol — for example: "
                "*research RELIANCE*, *technical analysis TCS*, or *analyse HDFCBANK*."
            )
        return (
            "I wasn't able to retrieve the data needed to answer your question right now. "
            "Please check that the backend services are running and try again."
        )

    # Build intent-specific response
    response_body = _format_results(intent, results, message)
    parts.append(response_body)

    # Critic issues footnote
    if critic_result.issues:
        parts.append("")
        parts.append("*Data notes: " + "; ".join(critic_result.issues[:2]) + "*")

    return "\n\n".join(p for p in parts if p)


def _direct_answer(message: str, intent: str, context: Dict[str, Any]) -> str:
    """Fallback for intents that need no tools."""
    answers = {
        "GENERAL_QUESTION": None,  # handled dynamically below
        "CLARIFICATION_REQUIRED": (
            "Could you give me a bit more detail? For example: a specific stock symbol, "
            "what analysis you're looking for, or a portfolio question."
        ),
        "MONITORING_REQUEST": (
            "I can set up monitoring tasks to track price levels, technical events, or "
            "portfolio conditions. Use the Monitoring section to configure alerts, "
            "or tell me: *monitor [SYMBOL] when price crosses [LEVEL]*."
        ),
        "ALERT_CONFIGURATION": (
            "To configure an alert, tell me the symbol, the condition "
            "(e.g., 'price above 150', 'RSI below 30'), and I'll set it up for you."
        ),
        "PORTFOLIO_ACTION": (
            "Portfolio actions (buying, selling, adjusting positions) require your explicit "
            "confirmation. Please describe the action and I'll walk you through it step by step."
        ),
        "STOCK_RESEARCH": (
            "I can research any Indian stock for you. Tell me which one — for example: "
            "*research RELIANCE*, *analyse TCS*, or *tell me about HDFC Bank*."
        ),
        "STOCK_SCANNING": (
            "I can scan for momentum stocks, breakout setups, or swing trading opportunities. "
            "Try: *scan for momentum stocks*, *find breakout setups*, "
            "or *find potential swing trading opportunities*."
        ),
        "CAPITAL_ALLOCATION": (
            "I can help size a position. Tell me the stock, your entry price, and stop-loss — "
            "for example: *how many shares of RELIANCE at ₹2800 with stop at ₹2750?*"
        ),
        "TRADE_PLANNING": (
            "I can build a trade plan. Tell me the stock you're considering — "
            "for example: *create a trading plan for INFY* or *should I buy TCS?*"
        ),
    }
    # Dynamic GENERAL_QUESTION — greeting vs generic
    if intent == "GENERAL_QUESTION":
        import re as _re
        greet = _re.match(
            r'^\s*(hi|hello|hey|howdy|good (?:morning|evening|afternoon|night)'
            r'|thanks|thank you|bye|goodbye|great|awesome|ok|okay|sure|got it|perfect)\s*[!?.]*\s*$',
            message.strip().lower()
        )
        if greet:
            return (
                "Hello! I'm SwingPilot AI, your trading assistant. "
                "Ask me about any stock, your portfolio, market conditions, or trade ideas. "
                "What would you like to explore?"
            )
        return (
            "I'm SwingPilot AI, your trading assistant. I can help with:\n"
            "- **Stock research** — *research RELIANCE* or just *Reliance*\n"
            "- **Technical analysis** — *TCS chart* or *HDFC Bank technicals*\n"
            "- **Portfolio review** — *show my portfolio*\n"
            "- **Market scan** — *scan for momentum stocks*\n"
            "- **Trade planning** — *should I buy Infosys?*\n\n"
            "What would you like to explore?"
        )

    return answers.get(
        intent,
        "How can I help you with your trading today? "
        "You can ask about stocks, your portfolio, market conditions, or trade ideas.",
    )


def _fmt(val, default="N/A"):
    """Format a value nicely — Decimal/float/None aware."""
    if val is None:
        return default
    if isinstance(val, float):
        return f"{val:,.2f}"
    return str(val)


def _format_results(intent: str, results: Dict[str, Any], message: str) -> str:
    """Format tool results into a natural, readable response."""
    sections: List[str] = []

    # ── PORTFOLIO ──────────────────────────────────────────────────────────
    if "portfolio_overview" in results:
        po = results["portfolio_overview"]
        if isinstance(po, dict):
            acct = po.get("account", po)  # nested account dict or flat
            if isinstance(acct, dict):
                equity   = _fmt(acct.get("total_equity"))
                cash     = _fmt(acct.get("available_cash"))
                invested = _fmt(acct.get("invested_capital"))
                upnl     = _fmt(acct.get("unrealized_pnl"))
                rpnl     = _fmt(acct.get("realized_pnl"))
                ret_pct  = _fmt(acct.get("portfolio_return_pct"))
            else:
                equity = cash = invested = upnl = rpnl = ret_pct = "N/A"

            open_count   = po.get("open_count", 0)
            closed_count = po.get("closed_count", 0)
            note         = po.get("note", "")

            # Performance block
            perf = po.get("performance", {})
            win_rate = _fmt(perf.get("win_rate_pct")) if isinstance(perf, dict) else "N/A"

            lines = [
                "## Portfolio Overview",
                "",
                f"| Metric | Value |",
                f"|---|---|",
                f"| Total Equity | ₹{equity} |",
                f"| Available Cash | ₹{cash} |",
                f"| Invested Capital | ₹{invested} |",
                f"| Unrealised P&L | ₹{upnl} |",
                f"| Realised P&L | ₹{rpnl} |",
                f"| Open Positions | {open_count} |",
                f"| Closed Trades | {closed_count} |",
            ]
            if win_rate != "N/A":
                lines.append(f"| Win Rate | {win_rate}% |")
            if note:
                lines.append("")
                lines.append(f"*{note}*")
            sections.append("\n".join(lines))

    if "portfolio_positions" in results:
        pp = results["portfolio_positions"]
        positions = pp.get("positions", []) if isinstance(pp, dict) else pp
        if isinstance(positions, list) and positions:
            rows = ["## Open Positions", "", "| Symbol | Qty | Avg Price | Invested | P&L |", "|---|---|---|---|---|"]
            for p in positions[:10]:
                if isinstance(p, dict):
                    sym  = p.get("symbol", p.get("ticker", "?"))
                    qty  = p.get("quantity", p.get("qty", "?"))
                    avg  = _fmt(p.get("avg_price", p.get("average_price")))
                    inv  = _fmt(p.get("invested", p.get("invested_capital")))
                    pnl  = _fmt(p.get("unrealized_pnl", p.get("pnl")))
                    rows.append(f"| {sym} | {qty} | ₹{avg} | ₹{inv} | ₹{pnl} |")
            sections.append("\n".join(rows))
        elif not positions:
            sections.append("You have no open positions currently.")

    # ── MARKET ─────────────────────────────────────────────────────────────
    if "market_regime" in results:
        r = results["market_regime"]
        if isinstance(r, dict):
            classification = r.get("label") or r.get("regime", "Unknown")
            posture_label  = r.get("posture_label") or r.get("posture", "")
            posture_detail = r.get("posture_detail", "")
            conf           = r.get("confidence")
            evidence       = r.get("evidence", [])
            components     = r.get("components", [])
            limitations    = r.get("limitations", [])

            conf_pct = f"{int(conf * 100)}%" if isinstance(conf, float) else "N/A"

            lines = [
                "## Market Regime",
                "",
                f"| Field | Value |",
                f"|---|---|",
                f"| Regime | **{classification}** |",
                f"| Posture | {posture_label} |",
                f"| Confidence | {conf_pct} |",
            ]
            if posture_detail:
                lines.append(f"| Outlook | {posture_detail} |")
            text = "\n".join(lines)

            # Component breakdown table
            avail = [c for c in components if c.get("available", True) and c.get("score") is not None]
            if avail:
                text += "\n\n**Signal Breakdown:**\n\n"
                text += "| Signal | Score | Detail |\n|---|---|---|\n"
                for c in avail:
                    score = c.get("score", "")
                    score_str = f"{score:+.2f}" if isinstance(score, (int, float)) else str(score)
                    text += f"| {c.get('label','?')} | {score_str} | {c.get('detail','')} |\n"

            # Evidence bullets
            if isinstance(evidence, list) and evidence:
                text += "\n\n**Key Evidence:**\n"
                for e in evidence[:4]:
                    text += f"\n- {e}"

            # Limitations note
            if limitations:
                text += f"\n\n*Note: {limitations[0]}*"

            sections.append(text)

    if "market_briefing" in results:
        b = results["market_briefing"]
        if isinstance(b, dict):
            summary = b.get("summary", b.get("text", ""))
            if summary and "market_regime" not in results:
                sections.append(f"## Market Briefing\n\n{summary}")

    if "sector_data" in results:
        sd = results["sector_data"]
        if isinstance(sd, dict):
            items = sd.get("sectors", [])
            if items:
                rows = ["## Sector Performance", "", "| Sector | Change |", "|---|---|"]
                for item in items[:8]:
                    if isinstance(item, dict):
                        rows.append(f"| {item.get('name','?')} | {_fmt(item.get('change_pct', item.get('performance')))}% |")
                sections.append("\n".join(rows))

    # ── TECHNICAL ──────────────────────────────────────────────────────────
    if "technical_score" in results:
        import re as _re2
        s = results["technical_score"]
        if not isinstance(s, dict):
            try: s = s.__dict__
            except AttributeError:
                try: s = dict(s)
                except Exception: s = {}
        if s:
            sym = s.get("symbol", "")
            raw_score = s.get("score", s.get("total", s.get("overall_score", "")))
            raw_str   = str(raw_score)

            # Extract total from string like "TechnicalScore(total=61.8, ...)"
            m_total = _re2.search(r"total=([\d.]+)", raw_str)
            total   = float(m_total.group(1)) if m_total else None

            # Extract positives / negatives lists from string repr
            m_pos = _re2.search(r"positives=\[([^\]]*)\]", raw_str)
            m_neg = _re2.search(r"negatives=\[([^\]]*)\]", raw_str)
            def _parse_list(m):
                if not m: return []
                raw = m.group(1)
                return [x.strip().strip("'\"") for x in _re2.split(r",(?=\s*['\"])", raw) if x.strip().strip("'\"")]
            positives = _parse_list(m_pos)
            negatives = _parse_list(m_neg)

            # Build component rows from "ComponentScore(key=..., label=..., value=..., detail=...)"
            comp_matches = _re2.findall(
                r"ComponentScore\(key='([^']*)',\s*label='([^']*)',\s*value=([\d.]+),.*?detail='([^']*)'\)",
                raw_str
            )

            if total is not None:
                score_num = total
            else:
                try: score_num = float(raw_str)
                except ValueError: score_num = None

            if score_num is not None:
                if score_num >= 70:   label = "🟢 Bullish"
                elif score_num >= 50: label = "🟡 Neutral"
                else:                 label = "🔴 Bearish"
                score_disp = f"{score_num:.1f}"
            else:
                label = ""
                score_disp = str(raw_score)[:20]

            text = f"## Technical Score — {sym}\n\n**Score: {score_disp}/100** {label}\n\n"

            if comp_matches:
                text += "| Component | Value | Detail |\n|---|---|---|\n"
                for key, lbl, val, detail in comp_matches:
                    detail_short = detail[:55] + "..." if len(detail) > 55 else detail
                    text += f"| {lbl} | {float(val):.2f} | {detail_short} |\n"
            
            if positives:
                text += "\n**✅ Positives:**\n"
                for p in positives[:3]:
                    text += f"- {p}\n"
            if negatives:
                text += "\n**⚠️ Concerns:**\n"
                for n in negatives[:3]:
                    text += f"- {n}\n"

            sections.append(text.rstrip())


    if "technical_setups" in results:
        su = results["technical_setups"]
        if isinstance(su, dict):
            setups = su.get("setups", [])
            if setups:
                rows = ["**Chart Setups Detected:**"]
                for setup in setups[:5]:
                    rows.append(f"- {setup}")
                sections.append("\n".join(rows))

    # ── FUNDAMENTALS ───────────────────────────────────────────────────────
    if "fundamentals_metrics" in results:
        fm = results["fundamentals_metrics"]
        if not isinstance(fm, dict):
            try: fm = fm.__dict__
            except AttributeError: fm = {}
        if fm:
            sym     = fm.get("symbol", "")
            period  = fm.get("period", "")
            metrics = fm.get("metrics", {})  # nested dict of metric dicts
            
            def _get_metric(d, *keys):
                """Pull value from nested metrics dict or flat dict."""
                for k in keys:
                    if k in d:
                        v = d[k]
                        if isinstance(v, dict):
                            return v.get("value") or v.get("formatted") or v.get("raw")
                        return v
                return None

            pe   = _get_metric(metrics, "pe_ratio", "pe") or _get_metric(fm, "pe_ratio", "pe")
            pb   = _get_metric(metrics, "pb_ratio", "pb")
            eps  = _get_metric(metrics, "eps_basic", "eps")
            roe  = _get_metric(metrics, "roe", "return_on_equity")
            debt = _get_metric(metrics, "debt_to_equity", "de_ratio")
            npm  = _get_metric(metrics, "net_profit_margin", "npm")
            opm  = _get_metric(metrics, "operating_margin")
            mcap = _get_metric(metrics, "market_cap")

            text = f"## Fundamentals — {sym}"
            if period: text += f" ({period})"
            text += "\n\n| Metric | Value |\n|---|---|"

            def _fmtv(v, pct=False, cr=False):
                if v is None: return None
                try:
                    f = float(v)
                    if cr:   return f"₹{f/1e7:.0f} Cr"
                    if pct:  return f"{f:.1f}%"
                    return f"{f:.2f}"
                except (TypeError, ValueError):
                    return str(v)

            rows = []
            if _fmtv(pe):   rows.append(f"| P/E Ratio | {_fmtv(pe)} |")
            if _fmtv(pb):   rows.append(f"| P/B Ratio | {_fmtv(pb)} |")
            if _fmtv(eps):  rows.append(f"| EPS | ₹{_fmtv(eps)} |")
            if _fmtv(roe):  rows.append(f"| ROE | {_fmtv(roe, pct=True)} |")
            if _fmtv(debt): rows.append(f"| Debt/Equity | {_fmtv(debt)} |")
            if _fmtv(npm):  rows.append(f"| Net Margin | {_fmtv(npm, pct=True)} |")
            if _fmtv(opm):  rows.append(f"| Operating Margin | {_fmtv(opm, pct=True)} |")
            if _fmtv(mcap): rows.append(f"| Market Cap | {_fmtv(mcap, cr=True)} |")

            if rows:
                text += "\n" + "\n".join(rows)
                sections.append(text)
            else:
                sections.append(f"## Fundamentals — {sym}\n\nData retrieved; key metrics not available for this symbol.")

    if "fundamentals_quality" in results:
        fq = results["fundamentals_quality"]
        if isinstance(fq, dict):
            sym   = fq.get("symbol", "")
            score = fq.get("quality_score", fq.get("score", "N/A"))
            grade = fq.get("grade", "")
            notes = fq.get("notes", fq.get("summary", ""))
            text  = f"**Quality Score** {sym}: **{score}/100**"
            if grade: text += f" ({grade})"
            if notes: text += f"\n\n{notes}"
            sections.append(text)

    # ── NEWS ───────────────────────────────────────────────────────────────
    if "news_company" in results:
        nc = results["news_company"]
        if isinstance(nc, dict):
            headlines = nc.get("headlines", nc.get("news", nc.get("articles", [])))
            if isinstance(headlines, list) and headlines:
                rows = ["## Latest News", ""]
                for h in headlines[:5]:
                    if isinstance(h, dict):
                        title = h.get("title", h.get("headline", str(h)))
                        rows.append(f"- {title}")
                    else:
                        rows.append(f"- {h}")
                sections.append("\n".join(rows))

    # ── RISK ───────────────────────────────────────────────────────────────
    if "risk_profile" in results:
        rp = results["risk_profile"]
        if isinstance(rp, dict):
            max_risk  = _fmt(rp.get("max_risk_per_trade_pct", rp.get("max_risk_pct")))
            max_dd    = _fmt(rp.get("max_drawdown_pct"))
            max_conc  = _fmt(rp.get("max_concentration_pct"))
            text = "## Risk Profile\n\n"
            items = []
            if max_risk != "N/A": items.append(f"- Max risk per trade: **{max_risk}%**")
            if max_dd   != "N/A": items.append(f"- Max drawdown: **{max_dd}%**")
            if max_conc != "N/A": items.append(f"- Max single-stock concentration: **{max_conc}%**")
            sections.append(text + "\n".join(items) if items else text + "Profile data retrieved.")

    if "risk_assess" in results:
        ra = results["risk_assess"]
        if isinstance(ra, dict):
            sym   = ra.get("symbol", "")
            level = ra.get("risk_level", ra.get("level", ra.get("rating", "N/A")))
            notes = ra.get("notes", ra.get("summary", ""))
            text  = f"**Risk Assessment** {sym}: **{level}**"
            if notes: text += f"\n\n{notes}"
            sections.append(text)

    if "risk_size" in results:
        rs = results["risk_size"]
        if isinstance(rs, dict):
            shares = rs.get("shares", rs.get("position_size", rs.get("qty", "N/A")))
            risk_amt = _fmt(rs.get("risk_amount", rs.get("risk_inr")))
            text = f"**Suggested Position Size**: {shares} shares"
            if risk_amt != "N/A": text += f" (risk: ₹{risk_amt})"
            sections.append(text)

    # ── DECISION ───────────────────────────────────────────────────────────
    if "decision_assess" in results:
        da = results["decision_assess"]
        if isinstance(da, dict):
            sym     = da.get("symbol", "")
            verdict = da.get("verdict", da.get("decision", da.get("action", "N/A")))
            score   = _fmt(da.get("score", da.get("confidence")))
            bull    = da.get("bullish_case", da.get("bull", ""))
            bear    = da.get("bearish_case", da.get("bear", ""))
            text    = f"## Trade Decision — {sym}\n\n**Verdict**: {verdict}"
            if score != "N/A": text += f"  |  **Confidence**: {score}"
            if bull:  text += f"\n\n🟢 **Bull case**: {bull}"
            if bear:  text += f"\n\n🔴 **Bear case**: {bear}"
            sections.append(text)

    # ── SCANNER ────────────────────────────────────────────────────────────
    if "scanner_scan" in results:
        sc = results["scanner_scan"]
        if isinstance(sc, dict):
            hits = sc.get("results", sc.get("stocks", []))
            if isinstance(hits, list) and hits:
                rows = [f"## Scan Results ({len(hits)} matches)", "", "| Symbol | Score | Reason |", "|---|---|---|"]
                for h in hits[:10]:
                    if isinstance(h, dict):
                        sym    = h.get("symbol", h.get("ticker", "?"))
                        score  = h.get("score", "")
                        reason = h.get("reason", h.get("signal", ""))
                        rows.append(f"| {sym} | {score} | {reason} |")
                sections.append("\n".join(rows))
            else:
                sections.append("No stocks matched the scan criteria.")

    # ── STRATEGY ───────────────────────────────────────────────────────────
    if "strategy_list" in results:
        sl = results["strategy_list"]
        strats = sl if isinstance(sl, list) else sl.get("strategies", [])
        if strats:
            rows = ["## Your Strategies", ""]
            for s in strats[:5]:
                if isinstance(s, dict):
                    rows.append(f"- **{s.get('name','?')}** — {s.get('description', s.get('summary',''))}")
            sections.append("\n".join(rows))

    # ── JOURNAL ────────────────────────────────────────────────────────────
    if "journal_stats" in results:
        js = results["journal_stats"]
        if isinstance(js, dict):
            wr  = js.get("win_rate", js.get("win_rate_pct", "N/A"))
            rm  = _fmt(js.get("avg_r_multiple", js.get("average_r")))
            cnt = js.get("total_trades", js.get("trade_count", ""))
            text = "## Journal Stats\n\n"
            items = []
            if wr  != "N/A": items.append(f"- Win rate: **{wr}%**")
            if rm  != "N/A": items.append(f"- Avg R-multiple: **{rm}**")
            if cnt:           items.append(f"- Total trades: **{cnt}**")
            sections.append(text + "\n".join(items) if items else text + "No trades recorded yet.")

    # ── FALLBACK ───────────────────────────────────────────────────────────
    if not sections:
        for name, val in list(results.items())[:2]:
            snippet = json.dumps(val, default=str)[:300]
            sections.append(f"**{name}**: {snippet}")

    return "\n\n---\n\n".join(sections)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class AgentResponse:
    def __init__(
        self,
        content: str,
        intent: str,
        tool_calls: List[Dict[str, Any]],
        critic: Dict[str, Any],
        needs_confirm: bool,
    ):
        self.content = content
        self.intent = intent
        self.tool_calls = tool_calls
        self.critic = critic
        self.needs_confirm = needs_confirm


def run(
    message: str,
    history: Optional[List[Dict[str, Any]]] = None,
    context: Optional[Dict[str, Any]] = None,
) -> AgentResponse:
    """
    Full orchestration loop.
    Returns an AgentResponse with content and metadata.
    """
    history = history or []
    context = context or {}

    # 1. UNDERSTAND + PLAN — inject history so planner can resolve follow-up symbols
    planning_context = {**context, "history": history}
    plan = build_plan(message, planning_context)

    # 2. HIGH-IMPACT gate
    if plan.needs_confirm:
        return AgentResponse(
            content=(
                "⚠️ **Confirmation required**: This action would modify your portfolio. "
                "Please confirm you want to proceed and provide the full details "
                "(symbol, quantity, action type)."
            ),
            intent=plan.intent,
            tool_calls=[],
            critic={"verdict": PASS, "issues": [], "confidence": 1.0},
            needs_confirm=True,
        )

    # 3. CLARIFICATION gate
    if plan.intent == "CLARIFICATION_REQUIRED":
        return AgentResponse(
            content=_direct_answer(message, plan.intent, context),
            intent=plan.intent,
            tool_calls=[],
            critic={"verdict": PASS, "issues": [], "confidence": 1.0},
            needs_confirm=False,
        )

    # 3b. SYMBOL REQUIRED gate — ask user rather than run tools that will all fail
    _symbol_required_intents = {
        "STOCK_RESEARCH", "TECHNICAL_ANALYSIS", "FUNDAMENTAL_ANALYSIS",
        "NEWS_ANALYSIS", "HOLDING_REVIEW", "RISK_ASSESSMENT",
    }
    if plan.intent in _symbol_required_intents and not plan.symbol:
        return AgentResponse(
            content=(
                "Which stock would you like me to look at? "
                "Please include a ticker symbol — for example: "
                "*research RELIANCE*, *technical analysis TCS*, or *analyse HDFCBANK*."
            ),
            intent=plan.intent,
            tool_calls=[],
            critic={"verdict": PASS, "issues": [], "confidence": 1.0},
            needs_confirm=False,
        )

    # 4. SELECT TOOLS + EXECUTE
    tool_calls = execute_plan(
        plan.tools, message,
        symbol=plan.symbol,
        entry_price=plan.entry_price,
        stop_loss=plan.stop_loss,
    )

    # 5. VALIDATE + CRITIQUE
    critic_result = critique(tool_calls, plan.intent)

    # 6. SYNTHESIZE + RESPOND
    content = _synthesize(message, plan.intent, tool_calls, critic_result, context)

    return AgentResponse(
        content=content,
        intent=plan.intent,
        tool_calls=[tc.to_dict() for tc in tool_calls],
        critic=critic_result.to_dict(),
        needs_confirm=False,
    )
