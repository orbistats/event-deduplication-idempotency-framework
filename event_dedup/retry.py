"""Bounded retry with exponential backoff and full jitter."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Callable, TypeVar

from .errors import TransientError

T = TypeVar("T")


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 5
    base_delay: float = 0.1
    max_delay: float = 5.0

    def __post_init__(self):
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.base_delay < 0 or self.max_delay < self.base_delay:
            raise ValueError("need 0 <= base_delay <= max_delay")

    def delay(self, attempt: int, rand: Callable[[], float] = random.random) -> float:
        """Full jitter: uniform between 0 and the capped exponential value."""
        ceiling = min(self.max_delay, self.base_delay * (2 ** min(attempt - 1, 30)))
        return ceiling * rand()

    def run(self, fn: Callable[[], T], *, sleep: Callable[[float], None] = time.sleep,
            rand: Callable[[], float] = random.random) -> T:
        for attempt in range(1, self.max_attempts + 1):
            try:
                return fn()
            except TransientError:
                if attempt == self.max_attempts:
                    raise
                sleep(self.delay(attempt, rand))
        raise AssertionError("unreachable")
