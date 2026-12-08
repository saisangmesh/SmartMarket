"""In-memory sliding-window limiter for failed deployment-password attempts.

Each serverless instance keeps its own counters, so this slows brute-force attempts
rather than enforcing a global limit. For a shared limit, back this with Redis or
Vercel's firewall rules (see SECURITY.md).
"""

from __future__ import annotations

import threading
import time

MAX_TRACKED_KEYS = 5_000


class FailedAttemptLimiter:
    """Track failed attempts per client key and block keys that exceed the limit."""

    def __init__(self, max_failures: int = 10, window_seconds: float = 900.0) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> list[float]:
        recent = [t for t in self._failures.get(key, []) if now - t < self.window_seconds]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def is_blocked(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            return len(self._prune(key, now)) >= self.max_failures

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._failures) >= MAX_TRACKED_KEYS and key not in self._failures:
                # Drop the oldest tracked key so memory stays bounded under attack.
                oldest = min(self._failures, key=lambda k: self._failures[k][-1])
                self._failures.pop(oldest, None)
            recent = self._prune(key, now)
            recent.append(now)
            self._failures[key] = recent

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
