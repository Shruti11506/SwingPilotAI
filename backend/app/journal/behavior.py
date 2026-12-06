"""Behavioral pattern detection for trading journal — pure Python, no DB."""

from __future__ import annotations

from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Individual trade scoring
# ---------------------------------------------------------------------------

def score_process(entry: Dict[str, Any]) -> int:
    """
    Score the process quality of a single trade 0-100.

    Rubric (additive):
      - Has pre_trade_notes (non-empty)       +15
      - Has post_trade_notes (non-empty)      +15
      - Has lessons_learned (non-empty)       +10
      - emotion_score provided                +10
      - followed_plan == True                 +20
      - followed_plan == False                 +5  (still filled it in)
      - has stop_loss set                     +10
      - has take_profit set                   +10
      - setup_type provided                   +5
      - market_condition provided             +5
    """
    score = 0
    if entry.get("pre_trade_notes", "").strip():
        score += 15
    if entry.get("post_trade_notes", "").strip():
        score += 15
    if entry.get("lessons_learned", "").strip():
        score += 10
    if entry.get("emotion_score") is not None:
        score += 10
    if entry.get("followed_plan") is True:
        score += 20
    elif entry.get("followed_plan") is False:
        score += 5
    if entry.get("stop_loss") is not None:
        score += 10
    if entry.get("take_profit") is not None:
        score += 10
    if entry.get("setup_type"):
        score += 5
    if entry.get("market_condition"):
        score += 5
    return min(score, 100)


def generate_summary(entry: Dict[str, Any]) -> str:
    """Generate a brief plain-text AI summary for a single entry."""
    direction = entry.get("direction", "long").upper()
    symbol = entry.get("symbol", "?")
    setup = entry.get("setup_type") or "untagged setup"
    outcome = entry.get("outcome", "open")
    pnl = entry.get("pnl")
    r = entry.get("r_multiple")
    followed = entry.get("followed_plan")
    emotion = entry.get("emotion_score")

    parts: list[str] = []
    pnl_str = f"${float(pnl):+.2f}" if pnl is not None else "open"
    r_str = f"{float(r):+.2f}R" if r is not None else ""
    result_str = f"{outcome.capitalize()} — {pnl_str}" + (f" ({r_str})" if r_str else "")
    parts.append(f"{direction} {symbol} via {setup}. {result_str}.")

    if followed is True:
        parts.append("Plan was followed.")
    elif followed is False:
        parts.append("Plan was NOT followed.")

    if emotion is not None:
        label = "calm" if emotion >= 7 else "stressed" if emotion <= 3 else "neutral"
        parts.append(f"Emotional state: {emotion}/10 ({label}).")

    lessons = entry.get("lessons_learned", "").strip()
    if lessons:
        trimmed = lessons[:120] + ("…" if len(lessons) > 120 else "")
        parts.append(f"Key lesson: {trimmed}")

    return " ".join(parts)


# ---------------------------------------------------------------------------
# Single-entry insight generation
# ---------------------------------------------------------------------------

def _insight(category: str, severity: str, title: str, body: str) -> Dict[str, str]:
    return {"category": category, "severity": severity, "title": title, "body": body}


def generate_insights(entry: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return a list of insight dicts for a single entry."""
    insights: list[dict] = []

    pnl = float(entry.get("pnl") or 0)
    r = float(entry.get("r_multiple") or 0) if entry.get("r_multiple") is not None else None
    emotion = entry.get("emotion_score")
    followed = entry.get("followed_plan")
    outcome = entry.get("outcome", "open")
    stop = entry.get("stop_loss")
    tp = entry.get("take_profit")

    # Rule violation
    if followed is False and outcome == "loss":
        insights.append(_insight(
            "discipline", "critical",
            "Plan deviation on a losing trade",
            "This trade resulted in a loss AND the plan was not followed. "
            "Deviating from the plan on losers is one of the strongest predictors of "
            "long-term underperformance. Review what caused the deviation.",
        ))
    elif followed is False:
        insights.append(_insight(
            "discipline", "warning",
            "Plan deviation detected",
            "The trade plan was not followed. Even profitable trades built on "
            "poor process erode discipline over time.",
        ))

    # High emotion
    if emotion is not None and emotion <= 3:
        insights.append(_insight(
            "psychology", "warning",
            "Elevated stress during this trade",
            f"Emotion score was {emotion}/10. High stress levels correlate with "
            "impulsive decisions. Consider if this state affected execution.",
        ))

    # Missing risk management
    if stop is None:
        insights.append(_insight(
            "risk", "warning",
            "No stop loss recorded",
            "Every closed trade should have a defined stop loss. Recording it "
            "enables R-multiple tracking and enforces pre-defined risk.",
        ))
    if tp is None and outcome in ("win",):
        insights.append(_insight(
            "risk", "info",
            "No take profit recorded",
            "Consider setting a target so you can track planned vs actual reward.",
        ))

    # Large loss
    if pnl < -500 or (r is not None and r < -2):
        insights.append(_insight(
            "risk", "critical",
            "Outsized loss",
            f"This trade lost {pnl:+.2f} ({f'{r:.2f}R' if r is not None else 'unknown R'}). "
            "Losses exceeding 2R suggest either the initial stop was too wide or the stop was moved.",
        ))

    # Excellent trade (positive process + profit)
    proc = score_process(entry)
    if proc >= 80 and outcome == "win":
        insights.append(_insight(
            "process", "info",
            "High-quality process on a winning trade",
            f"Process score {proc}/100. This is the type of trade to build your playbook around.",
        ))

    return insights


# ---------------------------------------------------------------------------
# Account-wide pattern detection
# ---------------------------------------------------------------------------

def detect_patterns(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Scan closed entries for recurring mistakes.
    Returns a list of pattern dicts compatible with MistakePattern model.
    """
    patterns: dict[str, dict] = {}

    def _upsert(name: str, category: str, description: str,
                suggestion: str, entry_id: Optional[int], pnl: float) -> None:
        if name not in patterns:
            patterns[name] = {
                "name": name,
                "category": category,
                "description": description,
                "suggestion": suggestion,
                "occurrences": 0,
                "total_pnl_impact": 0.0,
                "entry_ids": [],
            }
        patterns[name]["occurrences"] += 1
        patterns[name]["total_pnl_impact"] += pnl
        if entry_id is not None:
            patterns[name]["entry_ids"].append(entry_id)

    for e in entries:
        entry_id = e.get("id")
        pnl = float(e.get("pnl") or 0)
        outcome = e.get("outcome", "open")
        followed = e.get("followed_plan")
        emotion = e.get("emotion_score")
        stop = e.get("stop_loss")
        r = float(e.get("r_multiple") or 0) if e.get("r_multiple") is not None else None

        if outcome == "open":
            continue

        if followed is False and outcome == "loss":
            _upsert(
                "Plan Deviation → Loss",
                "discipline",
                "Consistently losing on trades where the plan was not followed.",
                "Create a hard rule: if you feel the urge to deviate, close the trade instead.",
                entry_id, pnl,
            )

        if emotion is not None and emotion <= 3 and outcome == "loss":
            _upsert(
                "High-Stress Trading",
                "psychology",
                "Losses cluster around low emotion-score (≤3) sessions.",
                "Implement a pre-trade checklist. If emotion score is ≤3, skip the trade.",
                entry_id, pnl,
            )

        if stop is None and outcome == "loss":
            _upsert(
                "Missing Stop Loss on Losers",
                "risk",
                "Losses occurred on trades with no stop loss defined.",
                "Never enter a trade without a predefined stop. Use hard stops in your broker.",
                entry_id, pnl,
            )

        if r is not None and r < -2 and outcome == "loss":
            _upsert(
                "Outsized Losses (> 2R)",
                "risk",
                "Multiple trades exceeded 2R loss, indicating stop management issues.",
                "Review whether stops were moved or if initial position sizing was too large.",
                entry_id, pnl,
            )

    # Only return patterns with ≥ 2 occurrences
    return [p for p in patterns.values() if p["occurrences"] >= 2]
