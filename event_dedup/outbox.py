"""Outbox relay: publishes committed messages at least once."""
from __future__ import annotations

import json
from typing import Any, Callable

from .store import SQLiteStore

Publisher = Callable[[str, str, Any], None]  # (topic, message_id, payload)


class OutboxRelay:
    def __init__(self, store: SQLiteStore, publish: Publisher, *,
                 lease_seconds: float = 30.0):
        self.store, self.publish, self.lease_seconds = store, publish, lease_seconds

    def _lease(self, limit: int) -> list[tuple]:
        with self.store._tx() as db:
            now = self.store.clock()
            rows = db.execute(
                "SELECT id,topic,message_id,payload FROM outbox"
                " WHERE sent_at IS NULL AND lease_until <= ? ORDER BY id LIMIT ?",
                (now, limit)).fetchall()
            for row in rows:
                db.execute("UPDATE outbox SET lease_until=?,attempts=attempts+1"
                           " WHERE id=?", (now + self.lease_seconds, row[0]))
            return rows

    def run_once(self, limit: int = 100) -> tuple[int, int]:
        """Returns (sent, failed). Failed rows become eligible after the lease."""
        sent = failed = 0
        for row_id, topic, message_id, payload in self._lease(limit):
            try:
                self.publish(topic, message_id, json.loads(payload))
            except Exception:
                failed += 1
                continue
            # A crash here means a re-send, so consumers dedupe on message_id.
            with self.store._tx() as db:
                db.execute("UPDATE outbox SET sent_at=? WHERE id=?",
                           (self.store.clock(), row_id))
            sent += 1
        return sent, failed
