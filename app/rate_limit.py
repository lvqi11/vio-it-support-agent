from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Deque


class SlidingWindowRateLimiter:
    def __init__(self, window_seconds: int = 60) -> None:
        self.window_seconds = window_seconds
        self._hits: dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int) -> tuple[bool, int]:
        if limit <= 0:
            return True, 0

        now = time.monotonic()
        hits = self._hits[key]
        cutoff = now - self.window_seconds
        while hits and hits[0] <= cutoff:
            hits.popleft()

        if len(hits) >= limit:
            retry_after = max(1, int(self.window_seconds - (now - hits[0])))
            return False, retry_after

        hits.append(now)
        return True, 0

    def clear(self) -> None:
        self._hits.clear()
