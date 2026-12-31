"""Bloom filter: a cheap "definitely new" pre-check.

It can say "maybe seen" for a new key, so NEVER drop an event on its answer.
Use it only to skip an expensive lookup when it says "definitely not seen".
"""
from __future__ import annotations

import hashlib
import math
from threading import Lock


class BloomFilter:
    def __init__(self, capacity: int, error_rate: float = 0.01):
        if capacity <= 0 or not 0 < error_rate < 1:
            raise ValueError("capacity > 0 and 0 < error_rate < 1 required")
        self.size = max(8, math.ceil(-capacity * math.log(error_rate) / math.log(2) ** 2))
        self.hashes = max(1, round(self.size / capacity * math.log(2)))
        self._bits = bytearray((self.size + 7) // 8)
        self._lock = Lock()

    def _positions(self, key: str):
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        h1 = int.from_bytes(digest[:8], "big")
        h2 = int.from_bytes(digest[8:16], "big") | 1
        return ((h1 + i * h2) % self.size for i in range(self.hashes))

    def add(self, key: str) -> None:
        with self._lock:
            for pos in self._positions(key):
                self._bits[pos // 8] |= 1 << (pos % 8)

    def __contains__(self, key: str) -> bool:
        return all(self._bits[p // 8] & (1 << (p % 8)) for p in self._positions(key))
