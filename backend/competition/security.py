"""Login rate limiting and invite token hashing."""
from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque

from django.conf import settings


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def client_key(request) -> str:
    """Client address. Behind Caddy, X-Forwarded-For carries the real client (Caddy
    replaces a client-supplied header), so it is used only when TRUST_PROXY is set."""
    meta = request.META
    forwarded = meta.get("HTTP_X_FORWARDED_FOR", "")
    if settings.WK_TRUST_PROXY and forwarded:
        return forwarded.split(",")[0].strip()
    return meta.get("REMOTE_ADDR", "unknown")


class FailureLimiter:
    """At most ``limit`` failed attempts per key within ``window`` seconds (per process)."""

    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        failures = self._failures[key]
        while failures and now - failures[0] > self.window:
            failures.popleft()
        return failures

    def blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.monotonic())) >= self.limit

    def fail(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._prune(key, now).append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_limiter = FailureLimiter(limit=10, window=300)
