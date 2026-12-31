import tempfile
import unittest

from event_dedup import EventEnvelope, SQLiteStore


class Clock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now


class StoreCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.clock = Clock()
        self.path = f"{tmp.name}/test.db"
        self.store = SQLiteStore(self.path, clock=self.clock)
        self.store.query("CREATE TABLE ledger (event_key TEXT, amount INTEGER)")


def event(key="evt-1", **payload):
    return EventEnvelope("test", key, payload or {"amount": 5})


def credit(tx, envelope):
    tx.execute("INSERT INTO ledger VALUES (?,?)",
               (envelope.event_key, envelope.payload["amount"]))
    return {"ok": True}
