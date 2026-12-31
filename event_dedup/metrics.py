"""Thread-safe counters and duration totals with Prometheus text output."""
from __future__ import annotations

from collections import Counter
from threading import Lock


class Metrics:
    def __init__(self):
        self._counts: Counter = Counter()
        self._seconds: Counter = Counter()
        self._lock = Lock()

    def inc(self, name: str, consumer: str, amount: int = 1) -> None:
        with self._lock:
            self._counts[(name, consumer)] += amount

    def observe(self, name: str, consumer: str, seconds: float) -> None:
        with self._lock:
            self._seconds[(name, consumer)] += seconds
            self._counts[(name + "_count", consumer)] += 1

    def get(self, name: str, consumer: str) -> int:
        with self._lock:
            return self._counts[(name, consumer)]

    def render(self) -> str:
        with self._lock:
            items = list(self._counts.items()) + list(self._seconds.items())
        lines = []
        for (name, consumer), value in sorted(items):
            label = consumer.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            lines.append(f'event_dedup_{name}{{consumer="{label}"}} {value}')
        return "\n".join(lines) + ("\n" if lines else "")
