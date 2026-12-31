"""State change and outgoing message commit together, then a relay sends."""
import tempfile

from _path import ROOT  # noqa: F401
from event_dedup import EventEnvelope, IdempotentProcessor, SQLiteStore
from event_dedup.outbox import OutboxRelay


def handler(tx, event):
    tx.apply_if_newer(event.payload["id"], event.payload["v"], event.payload)
    tx.enqueue("score.changed", event.event_key, event.payload)


with tempfile.TemporaryDirectory() as tmp:
    store = SQLiteStore(f"{tmp}/demo.db")
    processor = IdempotentProcessor(store, "scores", handler)
    event = EventEnvelope("demo", "evt-1", {"id": "SYN-1", "v": 1})
    processor.process(event)
    processor.process(event)
    relay = OutboxRelay(store, lambda topic, mid, body: print("publish", topic, mid))
    print("sent/failed:", relay.run_once())
    print("sent/failed:", relay.run_once())
