"""Provider registry and health tracking (Phase 5, step 8).

One place that knows which providers exist, which are enabled, which are merely
declared, and how each has behaved this process. The /providers route reads
this, so the UI can show a source's state instead of a silent empty panel.

A provider that cannot be used is listed with the reason rather than omitted.
Hiding an unavailable source is how a user ends up believing a company has no
news when in truth nothing was ever fetched.
"""

from datetime import datetime, timezone
from threading import Lock
from typing import Dict, List, Optional

from app.data.fundamentals_base import ProviderHealth

#: Providers that are described but deliberately not implemented, with the
#: reason. These appear in the health list so the gap is visible.
DECLARED_UNAVAILABLE: Dict[str, Dict[str, str]] = {
    "nse_announcements": {
        "label": "NSE corporate announcements & filings",
        "kind": "events",
        "note": (
            "NSE publishes no sanctioned public API. The endpoints the website uses "
            "require a primed browser session and their automated use is restricted by "
            "the site's terms, so SwingPilot does not call them. Official filings are "
            "therefore not a source here, and anything sourced from news is labelled as "
            "news - never as a filing."
        ),
    },
    "bse_announcements": {
        "label": "BSE corporate announcements & filings",
        "kind": "events",
        "note": (
            "Same position as NSE: no sanctioned public API, and automated access to the "
            "site's internal endpoints is restricted by its terms."
        ),
    },
    "shareholding_pattern": {
        "label": "Promoter & shareholding pattern",
        "kind": "fundamentals",
        "note": (
            "Promoter holding comes from exchange shareholding-pattern filings. There is "
            "no free structured source, and the provider's 'insiders %' is a different "
            "category that must not be substituted."
        ),
    },
    "broker_research": {
        "label": "Broker / analyst research",
        "kind": "fundamentals",
        "note": "Paid licensing only. Not enabled; no subscription has been purchased.",
    },
}


class ProviderRegistry:
    """Tracks provider outcomes. Thread-safe because FastAPI serves concurrently."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._health: Dict[str, ProviderHealth] = {}

    def register(
        self, key: str, label: str, kind: str, enabled: bool, configured: bool, note: str = ""
    ) -> ProviderHealth:
        with self._lock:
            existing = self._health.get(key)
            if existing is None:
                existing = ProviderHealth(
                    key=key, label=label, kind=kind, enabled=enabled,
                    configured=configured, note=note,
                )
                self._health[key] = existing
            else:
                existing.enabled = enabled
                existing.configured = configured
                existing.note = note or existing.note
            return existing

    def record_success(self, key: str) -> None:
        with self._lock:
            health = self._health.get(key)
            if health is None:
                return
            health.calls += 1
            health.last_ok_at = datetime.now(timezone.utc)
            health.last_error = None

    def record_failure(self, key: str, error: str, rate_limited: bool = False) -> None:
        with self._lock:
            health = self._health.get(key)
            if health is None:
                return
            health.calls += 1
            health.failures += 1
            health.last_error = error[:400]
            if rate_limited:
                health.rate_limited += 1

    def get(self, key: str) -> Optional[ProviderHealth]:
        with self._lock:
            return self._health.get(key)

    def all(self) -> List[ProviderHealth]:
        with self._lock:
            live = list(self._health.values())
        declared = [
            ProviderHealth(
                key=key, label=spec["label"], kind=spec["kind"],
                enabled=False, configured=False, note=spec["note"],
            )
            for key, spec in DECLARED_UNAVAILABLE.items()
            if key not in {h.key for h in live}
        ]
        return sorted(live + declared, key=lambda h: (h.kind, h.key))

    def reset(self) -> None:
        """Test-only, so one test's failures cannot leak into another's health."""
        with self._lock:
            self._health.clear()


#: Process-wide, like market_cache. Keys include the provider, so nothing is
#: shared between providers (the Phase 2 cache-leak lesson).
provider_registry = ProviderRegistry()
