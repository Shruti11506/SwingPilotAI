"""A small in-process TTL cache.

Yahoo's Indian index data is delayed, so refreshing faster than the TTL buys
nothing and risks a rate-limit block. Deliberately in-memory: a restart simply
refetches, and there is no cache file to go stale unnoticed.
"""

import threading
import time
from typing import Any, Callable, Dict, Optional, Tuple

from app.core.logging import get_logger

logger = get_logger(__name__)


class TTLCache:
    def __init__(self) -> None:
        self._store: Dict[str, Tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if time.monotonic() > expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        with self._lock:
            self._store[key] = (time.monotonic() + ttl_seconds, value)

    def get_or_set(self, key: str, ttl_seconds: int, factory: Callable[[], Any]) -> Any:
        hit = self.get(key)
        if hit is not None:
            logger.debug("cache hit: %s", key)
            return hit
        value = factory()
        self.set(key, value, ttl_seconds)
        return value

    def invalidate(self, key: str) -> bool:
        """Drop one entry. Used by an explicit refresh, so a forced refetch does
        not depend on the subtlety of setting a zero TTL and racing the clock."""
        with self._lock:
            return self._store.pop(key, None) is not None

    def invalidate_prefix(self, prefix: str) -> int:
        """Drop every entry under a prefix - one symbol's cached sections, say."""
        with self._lock:
            keys = [k for k in self._store if k.startswith(prefix)]
            for key in keys:
                del self._store[key]
            return len(keys)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def stats(self) -> Dict[str, int]:
        with self._lock:
            now = time.monotonic()
            live = sum(1 for exp, _ in self._store.values() if exp > now)
            return {"entries": len(self._store), "live": live}


market_cache = TTLCache()
