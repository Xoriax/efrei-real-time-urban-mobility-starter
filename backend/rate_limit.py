"""Limitation de débit par client, à fenêtre fixe, en mémoire (par instance d'API)."""
from __future__ import annotations

import threading
import time
from typing import Callable


class RateLimiter:
    def __init__(
        self, limit: int, window_seconds: int = 60, clock: Callable[[], float] = time.monotonic
    ):
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._started = clock()
        self._counts: dict[str, int] = {}
        self._lock = threading.Lock()

    def allow(self, client: str) -> bool:
        with self._lock:
            if self._clock() - self._started >= self._window:
                self._started, self._counts = self._clock(), {}
            count = self._counts.get(client, 0) + 1
            self._counts = {**self._counts, client: count}
            return count <= self._limit
