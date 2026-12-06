"""Lesson extraction and knowledge base helpers — pure Python."""

from __future__ import annotations

from typing import Any, Dict, List


def extract_lessons(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Pull lessons_learned text from entries and deduplicate by rough similarity.
    Returns list of {lesson, source_entry_ids, frequency}.
    """
    seen: dict[str, dict] = {}
    for e in entries:
        raw = (e.get("lessons_learned") or "").strip()
        if not raw:
            continue
        # Simple dedup: normalise whitespace and lowercase
        key = " ".join(raw.lower().split())[:200]
        if key not in seen:
            seen[key] = {"lesson": raw, "source_entry_ids": [], "frequency": 0}
        seen[key]["source_entry_ids"].append(e.get("id"))
        seen[key]["frequency"] += 1

    return sorted(seen.values(), key=lambda x: -x["frequency"])


def top_setups(
    entries: List[Dict[str, Any]], limit: int = 5
) -> List[Dict[str, Any]]:
    """Return best performing setup_types by average R-multiple."""
    groups: dict[str, list] = {}
    for e in entries:
        setup = (e.get("setup_type") or "unknown").strip()
        r = e.get("r_multiple")
        if r is not None:
            groups.setdefault(setup, []).append(float(r))

    result = []
    for setup, rs in groups.items():
        result.append({
            "setup_type": setup,
            "count": len(rs),
            "avg_r": round(sum(rs) / len(rs), 3),
            "win_rate": round(sum(1 for r in rs if r > 0) / len(rs), 4),
        })
    result.sort(key=lambda x: -x["avg_r"])
    return result[:limit]


def improvement_suggestions(
    win_rate: float,
    avg_r: float,
    plan_follow_rate: float,
    avg_emotion: float,
) -> List[str]:
    """Return prioritised improvement suggestions based on aggregated stats."""
    suggestions: list[str] = []

    if plan_follow_rate < 0.7:
        suggestions.append(
            f"Your plan-follow rate is {plan_follow_rate:.0%}. "
            "Aim for ≥90%. Consider journaling why you deviate in real time."
        )
    if win_rate < 0.45:
        suggestions.append(
            f"Win rate {win_rate:.0%} is below 45%. Review your entry criteria — "
            "are you entering on confirmation or anticipation?"
        )
    if avg_r < 0.5 and avg_r > -99:
        suggestions.append(
            f"Average R-multiple is {avg_r:.2f}. Focus on cutting losers earlier "
            "and letting winners run to your target."
        )
    if avg_emotion < 5:
        suggestions.append(
            f"Average emotion score {avg_emotion:.1f}/10. High stress trades "
            "tend to underperform. Build a pre-market routine to centre yourself."
        )
    if not suggestions:
        suggestions.append(
            "Strong fundamentals. Keep focusing on consistent process execution "
            "and incrementally increasing position size on high-confidence setups."
        )
    return suggestions
