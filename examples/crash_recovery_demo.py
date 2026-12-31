"""A worker dies holding a lease; another takes over after it expires."""
import tempfile

from _path import ROOT  # noqa: F401
from event_dedup import EventEnvelope, IdempotentProcessor, SQLiteStore


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


with tempfile.TemporaryDirectory() as tmp:
    clock = Clock()
    store = SQLiteStore(f"{tmp}/demo.db", clock=clock)
    event = EventEnvelope("demo", "evt-1", {"amount": 5})
    store.claim("billing", event, "worker-A", 30)  # A claims, then "crashes"
    worker_b = IdempotentProcessor(store, "billing", lambda tx, e: "done by B")
    print("while lease is live:", worker_b.process(event).outcome.value)
    clock.now += 31
    result = worker_b.process(event)
    print("after expiry:", result.outcome.value, "attempt", result.attempts)
