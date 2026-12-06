"""Critic — VALIDATE → CRITIQUE step (independent quality gate)."""

from __future__ import annotations

from typing import Any, Dict, List

from app.agent.executor import ToolCall

PASS = "PASS"
CAUTION = "CAUTION"
FAIL = "FAIL"


class CriticResult:
    def __init__(self, verdict: str, issues: List[str], confidence: float):
        self.verdict = verdict          # PASS | CAUTION | FAIL
        self.issues = issues
        self.confidence = confidence    # 0.0 – 1.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict": self.verdict,
            "issues": self.issues,
            "confidence": self.confidence,
        }


def critique(tool_calls: List[ToolCall], intent: str) -> CriticResult:
    """
    Independently evaluate the quality and completeness of tool execution.
    Returns a verdict the synthesizer uses to calibrate confidence.
    """
    issues: List[str] = []
    failed_tools: List[str] = []
    succeeded = 0

    for tc in tool_calls:
        if tc.error:
            failed_tools.append(tc.tool_name)
            issues.append(f"Tool {tc.tool_name} failed: {tc.error}")
        elif tc.result is None:
            issues.append(f"Tool {tc.tool_name} returned no data")
        else:
            succeeded += 1

    # Confidence based on success rate
    total = len(tool_calls) if tool_calls else 1
    confidence = round(succeeded / total, 2)

    # Verdict logic
    if not tool_calls:
        # No tools → direct answer, usually fine
        return CriticResult(PASS, [], 1.0)

    if confidence >= 0.75:
        verdict = PASS
    elif confidence >= 0.4:
        verdict = CAUTION
        issues.insert(0, f"{len(failed_tools)} of {total} tools failed — answer may be incomplete.")
    else:
        verdict = FAIL
        issues.insert(0, f"Most tools failed ({failed_tools}) — answer reliability is low.")

    # Domain-specific checks
    if intent == "RISK_ASSESSMENT" and not any(tc.tool_name == "risk_profile" for tc in tool_calls):
        issues.append("Risk assessment did not retrieve risk profile — results may miss user limits.")
        if verdict == PASS:
            verdict = CAUTION

    if intent == "TRADE_PLANNING" and confidence < 1.0:
        issues.append("Incomplete data for trade plan — verify before acting.")
        if verdict == PASS:
            verdict = CAUTION

    return CriticResult(verdict=verdict, issues=issues, confidence=confidence)
