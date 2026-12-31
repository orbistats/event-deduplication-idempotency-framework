"""Durable inbox store on SQLite.

Every public method is one atomic transaction on its own connection, so the
store is safe across threads and across processes on one host.
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Iterator

from .envelope import EventEnvelope
from .errors import LeaseLostError
from .identity import canonical_json
from .schema import SCHEMA


class ClaimStatus(str, Enum):
    CLAIMED = "claimed"      # you own it; do the work
    DUPLICATE = "duplicate"  # already done; reuse the stored result
    IN_FLIGHT = "in_flight"  # someone else owns a live lease
    CONFLICT = "conflict"    # same key, different content
    DEAD = "dead"            # parked in the dead-letter table


@dataclass(frozen=True)
class Claim:
    status: ClaimStatus
    token: int = 0
    attempts: int = 0
    result: Any = None


class Transaction:
    """What a handler receives. It cannot commit or roll back on its own."""

    _FORBIDDEN = ("BEGIN", "COMMIT", "END", "ROLLBACK", "SAVEPOINT", "RELEASE")

    def __init__(self, conn: sqlite3.Connection, clock: Callable[[], float]):
        self._conn = conn
        self._clock = clock

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        words = sql.split(None, 1)
        if words and words[0].upper().rstrip(";") in self._FORBIDDEN:
            raise RuntimeError("handlers must not control the transaction")
        return self._conn.execute(sql, params)

    def enqueue(self, topic: str, message_id: str, payload: Any) -> bool:
        """Transactional outbox insert. Returns False if already queued."""
        cur = self._conn.execute(
            "INSERT OR IGNORE INTO outbox(message_id,topic,payload,created_at)"
            " VALUES (?,?,?,?)",
            (message_id, topic, canonical_json(payload), self._clock()))
        return cur.rowcount == 1

    def apply_if_newer(self, entity_id: str, version: int, state: Any,
                       *, tiebreak: int = 0) -> bool:
        """Write state only if (version, tiebreak) is strictly greater."""
        cur = self._conn.execute(
            "INSERT INTO projection(entity_id,version,tiebreak,state,updated_at)"
            " VALUES (?,?,?,?,?)"
            " ON CONFLICT(entity_id) DO UPDATE SET version=excluded.version,"
            " tiebreak=excluded.tiebreak, state=excluded.state,"
            " updated_at=excluded.updated_at"
            " WHERE (excluded.version, excluded.tiebreak) >"
            " (projection.version, projection.tiebreak)",
            (entity_id, version, tiebreak, canonical_json(state), self._clock()))
        return cur.rowcount == 1


class SQLiteStore:
    def __init__(self, path: str, *, clock: Callable[[], float] = time.time,
                 busy_timeout: float = 5.0):
        if path == ":memory:":
            raise ValueError("use a file path; each operation opens its own connection")
        self.path = path
        self.clock = clock
        self.busy_timeout = busy_timeout
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=self.busy_timeout,
                               isolation_level=None)
        conn.execute("PRAGMA synchronous=FULL")
        return conn

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")  # take the write lock up front
            try:
                yield conn
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        finally:
            conn.close()

    def query(self, sql: str, params: tuple = ()) -> list[tuple]:
        conn = self._connect()
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    # -- claim / complete / fail ------------------------------------------

    def claim(self, consumer: str, envelope: EventEnvelope, owner: str,
              lease_seconds: float) -> Claim:
        key, fp = envelope.event_key, envelope.fingerprint
        with self._tx() as db:
            now = self.clock()
            row = db.execute(
                "SELECT fingerprint,status,attempts,lease_until,token,result"
                " FROM inbox WHERE consumer=? AND event_key=?",
                (consumer, key)).fetchone()
            if row is None:
                db.execute(
                    "INSERT INTO inbox(consumer,event_key,fingerprint,status,attempts,"
                    "lease_owner,lease_until,token,first_seen,updated_at)"
                    " VALUES (?,?,?,'PROCESSING',1,?,?,1,?,?)",
                    (consumer, key, fp, owner, now + lease_seconds, now, now))
                return Claim(ClaimStatus.CLAIMED, token=1, attempts=1)
            old_fp, status, attempts, lease_until, token, result = row
            if old_fp != fp:
                db.execute(
                    "INSERT OR IGNORE INTO conflicts"
                    "(consumer,event_key,fingerprint,envelope,seen_at) VALUES (?,?,?,?,?)",
                    (consumer, key, fp, envelope.to_json(), now))
                return Claim(ClaimStatus.CONFLICT, attempts=attempts)
            if status == "DONE":
                return Claim(ClaimStatus.DUPLICATE, attempts=attempts,
                             result=None if result is None else json.loads(result))
            if status == "DEAD":
                return Claim(ClaimStatus.DEAD, attempts=attempts)
            if status == "PROCESSING" and lease_until and lease_until > now:
                return Claim(ClaimStatus.IN_FLIGHT, attempts=attempts)
            db.execute(
                "UPDATE inbox SET status='PROCESSING',attempts=attempts+1,lease_owner=?,"
                "lease_until=?,token=token+1,updated_at=? WHERE consumer=? AND event_key=?",
                (owner, now + lease_seconds, now, consumer, key))
            return Claim(ClaimStatus.CLAIMED, token=token + 1, attempts=attempts + 1)

    def execute(self, consumer: str, event_key: str, token: int,
                work: Callable[[Transaction], Any]) -> Any:
        """Run business writes and mark DONE in ONE transaction."""
        with self._tx() as db:
            row = db.execute(
                "SELECT token,status FROM inbox WHERE consumer=? AND event_key=?",
                (consumer, event_key)).fetchone()
            if row is None or row[0] != token or row[1] != "PROCESSING":
                raise LeaseLostError(f"lease lost for {consumer}/{event_key}")
            result = work(Transaction(db, self.clock))
            db.execute(
                "UPDATE inbox SET status='DONE',result=?,lease_owner=NULL,"
                "lease_until=NULL,last_error=NULL,updated_at=?"
                " WHERE consumer=? AND event_key=?",
                (None if result is None else canonical_json(result),
                 self.clock(), consumer, event_key))
            return result

    def fail(self, consumer: str, envelope: EventEnvelope, token: int,
             error: str, *, dead: bool) -> None:
        with self._tx() as db:
            now = self.clock()
            cur = db.execute(
                "UPDATE inbox SET status=?,last_error=?,lease_owner=NULL,"
                "lease_until=NULL,updated_at=? WHERE consumer=? AND event_key=?"
                " AND token=? AND status='PROCESSING'",
                ("DEAD" if dead else "FAILED", error[:2000], now,
                 consumer, envelope.event_key, token))
            if cur.rowcount and dead:
                db.execute("INSERT OR REPLACE INTO dead_letters VALUES (?,?,?,?,?)",
                           (consumer, envelope.event_key, envelope.to_json(),
                            error[:2000], now))

    # -- operations --------------------------------------------------------

    def dead_letters(self, consumer: str, limit: int = 100) -> list[dict]:
        rows = self.query(
            "SELECT event_key,envelope,error,failed_at FROM dead_letters"
            " WHERE consumer=? ORDER BY failed_at LIMIT ?", (consumer, limit))
        return [{"event_key": k, "envelope": EventEnvelope.from_json(e),
                 "error": err, "failed_at": at} for k, e, err, at in rows]

    def requeue_dead(self, consumer: str, event_key: str) -> EventEnvelope:
        with self._tx() as db:
            row = db.execute("SELECT envelope FROM dead_letters WHERE consumer=?"
                             " AND event_key=?", (consumer, event_key)).fetchone()
            if row is None:
                raise KeyError(f"no dead letter {consumer}/{event_key}")
            db.execute("UPDATE inbox SET status='FAILED',attempts=0,updated_at=?"
                       " WHERE consumer=? AND event_key=?",
                       (self.clock(), consumer, event_key))
            db.execute("DELETE FROM dead_letters WHERE consumer=? AND event_key=?",
                       (consumer, event_key))
            return EventEnvelope.from_json(row[0])

    def purge(self, older_than_seconds: float, batch: int = 1000) -> int:
        """Delete old DONE rows. A redelivery after this WILL run again."""
        if older_than_seconds <= 0 or batch <= 0:
            raise ValueError("retention and batch must be positive")
        with self._tx() as db:
            cur = db.execute(
                "DELETE FROM inbox WHERE rowid IN (SELECT rowid FROM inbox"
                " WHERE status='DONE' AND updated_at < ? LIMIT ?)",
                (self.clock() - older_than_seconds, batch))
            return cur.rowcount

    def stats(self) -> dict:
        out = {s: 0 for s in ("PROCESSING", "DONE", "FAILED", "DEAD")}
        out.update(dict(self.query("SELECT status,COUNT(*) FROM inbox GROUP BY status")))
        out["conflicts"] = self.query("SELECT COUNT(*) FROM conflicts")[0][0]
        out["outbox_pending"] = self.query(
            "SELECT COUNT(*) FROM outbox WHERE sent_at IS NULL")[0][0]
        return out

    # -- checkpoints and projections ---------------------------------------

    def get_cursor(self, stream: str) -> int:
        rows = self.query("SELECT cursor FROM checkpoints WHERE stream=?", (stream,))
        return rows[0][0] if rows else 0

    def save_cursor(self, stream: str, cursor: int) -> None:
        """Forward-only checkpoint."""
        with self._tx() as db:
            db.execute(
                "INSERT INTO checkpoints VALUES (?,?,?) ON CONFLICT(stream) DO UPDATE"
                " SET cursor=excluded.cursor, updated_at=excluded.updated_at"
                " WHERE excluded.cursor > checkpoints.cursor",
                (stream, cursor, self.clock()))

    def get_state(self, entity_id: str) -> Any:
        rows = self.query("SELECT state FROM projection WHERE entity_id=?", (entity_id,))
        return json.loads(rows[0][0]) if rows else None
