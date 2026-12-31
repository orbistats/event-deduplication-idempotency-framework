"""Bounded in-memory sliding-window deduplicator (best effort, not durable).

Use it to thin out reconnect bursts in front of the durable inbox, never as
the only guard for side effects.
"""
from __future__ import annotations

import time
from collections import OrderedDict
from threading import Lock
from typing import Callable


class SlidingWindow:
    def __init__(self, ttl_seconds: float, max_entries: int = 100_000,
                 *, clock: Callable[[], float] = time.monotonic):
        if ttl_seconds <= 0 or max_entries <= 0:
            raise ValueError("ttl_seconds and max_entries must be positive")
        self.ttl, self.max_entries, self.clock = ttl_seconds, max_entries, clock
        self._items: OrderedDict[str, float] = OrderedDict()
        self._lock = Lock()

    def seen(self, key: str) -> bool:
        """True if key was recorded inside the window; records it otherwise."""
        with self._lock:
            now = self.clock()
            while self._items:
                _, at = next(iter(self._items.items()))
                if now - at < self.ttl:
                    break
                self._items.popitem(last=False)
            if key in self._items:
                return True
            self._items[key] = now
            if len(self._items) > self.max_entries:
                self._items.popitem(last=False)
            return False

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
