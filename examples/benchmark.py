"""Measure local throughput. Numbers depend on your disk; publish none as SLA."""
import tempfile
import time

from _path import ROOT  # noqa: F401
from event_dedup import EventEnvelope, IdempotentProcessor, SQLiteStore

N = 2000
with tempfile.TemporaryDirectory() as tmp:
    processor = IdempotentProcessor(SQLiteStore(f"{tmp}/b.db"), "bench", lambda t, e: None)
    events = [EventEnvelope("bench", f"e{i}", {"i": i}) for i in range(N)]
    for label in ("first delivery", "redelivery"):
        start = time.perf_counter()
        for event in events:
            processor.process(event)
        print(f"{label}: {N / (time.perf_counter() - start):,.0f} events/s")
