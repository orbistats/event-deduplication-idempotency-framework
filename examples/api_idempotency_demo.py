"""Idempotency-Key behaviour for your own write endpoint."""
import tempfile

from _path import ROOT  # noqa: F401
from event_dedup import SQLiteStore
from event_dedup.idempotency_key import IdempotencyKeyService

with tempfile.TemporaryDirectory() as tmp:
    store = SQLiteStore(f"{tmp}/demo.db")
    service = IdempotencyKeyService(store, "create-alert",
                                    lambda tx, body: {"alert": body["team"]})
    print(service.execute("tenant-1", "key-1", {"team": "Alpha"}))
    print(service.execute("tenant-1", "key-1", {"team": "Alpha"}))
    print(service.execute("tenant-1", "key-1", {"team": "Beta"}))
