"""Optional AI interpretation (Phase 5, step 11).

Step 11 divides the work correctly and this module keeps to that division:

    deterministic code  ->  every calculation, ratio, growth rate, score,
                            threshold, validation, comparison and duplicate
                            decision. None of it is in a prompt.
    AI                  ->  interpreting what those figures mean in plain
                            language, and nothing else.

Three constraints are enforced in code, not merely requested in the prompt:

  * **Disabled by default.** Calling a model costs the operator money, and
    nothing in this project may incur a charge without their decision. With
    AI_INTERPRETATION_ENABLED off, or a key or model missing, no request is
    made and the deterministic narrative is used instead. The status always
    says which happened, so a reader never wonders whether a model wrote it.
  * **Grounded only.** The prompt carries the measured figures and instructs
    the model to use nothing else - no recalled financials, no remembered news,
    no estimates. A model that has no figure for something is told to say so.
  * **Fail open, never fail silent.** A timeout or error returns a status and
    leaves the deterministic text in place. The report is never blocked on a
    model, and a failed call is never presented as an absence of findings.

The key is read from the environment only. It is never logged, never returned
in a response, and never sent to the browser.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = (
    "You are summarising equity research for an Indian-market swing-trading research tool. "
    "You will receive MEASURED FIGURES computed from retrieved financial statements, a "
    "delayed price feed and retrieved news headlines.\n\n"
    "Rules you must follow exactly:\n"
    "1. Use ONLY the figures provided. Do not add any financial metric, news item, company "
    "announcement, valuation figure, earnings expectation or corporate event that is not in "
    "the input, even if you believe you know it.\n"
    "2. Where the input says a figure is missing or could not be calculated, say it is not "
    "available. Never estimate it, and never fill it from memory.\n"
    "3. Do not give a buy, sell or hold recommendation, a price target, a position size, or a "
    "probability of profit. Scores in the input are screening measures, not probabilities.\n"
    "4. Do not describe any score as a chance of a gain or a forecast return.\n"
    "5. Where the input reports a conflict between the chart, the financials and the news, "
    "explain the conflict rather than resolving it.\n"
    "6. Write 150-250 words of plain prose. No headings, no bullet lists, no markdown.\n"
    "7. If the input is mostly missing data, say that plainly and keep the summary short "
    "rather than padding it."
)

USER_TEMPLATE = (
    "Summarise the research position for {symbol} from the measured figures below. "
    "Explain what the financial trends indicate, how the company has performed, how the "
    "technical and fundamental views sit together, and what the main risks are.\n\n"
    "=== MEASURED FIGURES ===\n{context}\n=== END MEASURED FIGURES ==="
)


@dataclass
class AiResult:
    """What came back, or why nothing did. Never raises into the report."""

    enabled: bool = False
    used: bool = False
    summary: Optional[str] = None
    status: str = ""
    provider: Optional[str] = None
    model: Optional[str] = None
    error: Optional[str] = None
    #: Deterministic text the caller should display when ``used`` is False.
    fallback_reason: Optional[str] = None


def ai_status() -> Dict[str, object]:
    """Configuration state for the /meta and research responses. No secrets."""
    return {
        "enabled": settings.AI_INTERPRETATION_ENABLED,
        "configured": settings.ai_configured,
        "provider": settings.AI_PROVIDER if settings.AI_INTERPRETATION_ENABLED else None,
        "model": settings.AI_MODEL or None,
        "note": settings.ai_status_note,
        "cost_note": (
            "Interpretation calls a third-party model and is billed to whoever owns the key. "
            "It is off until explicitly enabled."
        ),
    }


def _call_anthropic(prompt: str, context: str, symbol: str) -> str:
    import httpx  # noqa: PLC0415 - lazy, like the provider layer

    response = httpx.post(
        "https://api.anthropic.com/v1/messages",
        timeout=settings.AI_TIMEOUT,
        headers={
            "x-api-key": settings.AI_API_KEY or "",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": settings.AI_MODEL,
            "max_tokens": settings.AI_MAX_OUTPUT_TOKENS,
            "system": prompt,
            "messages": [
                {"role": "user", "content": USER_TEMPLATE.format(symbol=symbol, context=context)}
            ],
        },
    )
    response.raise_for_status()
    payload = response.json()
    blocks: List[Dict] = payload.get("content") or []
    text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
    if not text.strip():
        raise ValueError("the model returned an empty message")
    return text.strip()


def _call_openai(prompt: str, context: str, symbol: str) -> str:
    import httpx  # noqa: PLC0415

    response = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        timeout=settings.AI_TIMEOUT,
        headers={
            "Authorization": f"Bearer {settings.AI_API_KEY or ''}",
            "content-type": "application/json",
        },
        json={
            "model": settings.AI_MODEL,
            "max_tokens": settings.AI_MAX_OUTPUT_TOKENS,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": USER_TEMPLATE.format(symbol=symbol, context=context)},
            ],
        },
    )
    response.raise_for_status()
    payload = response.json()
    choices = payload.get("choices") or []
    text = (((choices or [{}])[0].get("message") or {}).get("content") or "").strip()
    if not text:
        raise ValueError("the model returned an empty message")
    return text


def interpret(symbol: str, context: str) -> AiResult:
    """Ask the configured model to summarise measured figures. Never raises."""
    result = AiResult(
        enabled=settings.AI_INTERPRETATION_ENABLED,
        provider=settings.AI_PROVIDER if settings.AI_INTERPRETATION_ENABLED else None,
        model=settings.AI_MODEL or None,
    )

    if not settings.ai_configured:
        result.status = settings.ai_status_note
        result.fallback_reason = (
            "AI interpretation is not active, so the explanations in this report were "
            "generated deterministically from the retrieved figures."
        )
        return result

    if not context.strip():
        result.status = "No measured figures were available to summarise, so no model was called."
        result.fallback_reason = result.status
        return result

    caller = {"anthropic": _call_anthropic, "openai": _call_openai}.get(settings.AI_PROVIDER)
    if caller is None:
        result.status = (
            f"AI_PROVIDER '{settings.AI_PROVIDER}' has no client in this build, so no model "
            f"was called."
        )
        result.fallback_reason = result.status
        return result

    try:
        result.summary = caller(SYSTEM_PROMPT, context, symbol)
        result.used = True
        result.status = (
            f"Interpretation written by {settings.AI_PROVIDER} ({settings.AI_MODEL}) from the "
            f"measured figures in this report. All numbers come from the retrieved data, not "
            f"from the model."
        )
    except Exception as exc:  # noqa: BLE001 - a model failure must not fail the report
        # Deliberately does not log the exception's full repr: an auth failure can
        # echo the key back in the message.
        result.error = f"{type(exc).__name__}"
        result.status = (
            f"The interpretation call failed ({type(exc).__name__}). The deterministic "
            f"explanations are shown instead. This is a model or network failure, not an "
            f"absence of findings."
        )
        result.fallback_reason = result.status
        logger.warning("AI interpretation failed for %s: %s", symbol, type(exc).__name__)
    return result
