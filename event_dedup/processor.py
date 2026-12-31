"""The idempotent consumer: claim, execute atomically, record the outcome."""
from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from .envelope import EventEnvelope
from .errors import LeaseLostError, PermanentError
from .metrics import Metrics
from .store import ClaimStatus, SQLiteStore, Transaction

log = logging.getLogger("event_dedup")

Handler = Callable[[Transaction, EventEnvelope], Any]


class Outcome(str, Enum):
    APPLIED = "applied"
    DUPLICATE = "duplicate"
    IN_FLIGHT = "in_flight"
    CONFLICT = "conflict"
    RETRY = "retry"
    DEAD = "dead"


@dataclass(frozen=True)
class Result:
    outcome: Outcome
    value: Any = None
    attempts: int = 0
    error: str | None = None

    @property
    def safe_to_ack(self) -> bool:
        """True when the broker/cursor may move past this message.

        Every such outcome is durably recorded in the database.
        """
        return self.outcome in (Outcome.APPLIED, Outcome.DUPLICATE,
                                Outcome.CONFLICT, Outcome.DEAD)


class IdempotentProcessor:
    def __init__(self, store: SQLiteStore, consumer: str, handler: Handler, *,
                 lease_seconds: float = 30.0, max_attempts: int = 5,
                 worker_id: str | None = None, metrics: Metrics | None = None):
        if not consumer:
            raise ValueError("consumer name is required")
        if lease_seconds <= 0 or max_attempts < 1:
            raise ValueError("lease_seconds > 0 and max_attempts >= 1 required")
        self.store, self.consumer, self.handler = store, consumer, handler
        self.lease_seconds, self.max_attempts = lease_seconds, max_attempts
        self.worker_id = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
        self.metrics = metrics or Metrics()

    def process(self, envelope: EventEnvelope) -> Result:
        claim = self.store.claim(self.consumer, envelope, self.worker_id,
                                 self.lease_seconds)
        if claim.status is ClaimStatus.DUPLICATE:
            return self._done(Outcome.DUPLICATE, claim.result, claim.attempts)
        if claim.status is ClaimStatus.IN_FLIGHT:
            return self._done(Outcome.IN_FLIGHT, attempts=claim.attempts)
        if claim.status is ClaimStatus.CONFLICT:
            log.warning("conflict consumer=%s key=%s", self.consumer, envelope.event_key)
            return self._done(Outcome.CONFLICT, attempts=claim.attempts)
        if claim.status is ClaimStatus.DEAD:
            return self._done(Outcome.DEAD, attempts=claim.attempts)

        if claim.attempts > self.max_attempts:
            # Repeated crashes never reach fail(); stop the poison loop here.
            self.store.fail(self.consumer, envelope, claim.token,
                            "attempt budget exhausted (worker crashed?)", dead=True)
            return self._done(Outcome.DEAD, attempts=claim.attempts)

        started = time.monotonic()
        try:
            value = self.store.execute(self.consumer, envelope.event_key, claim.token,
                                       lambda tx: self.handler(tx, envelope))
        except LeaseLostError as exc:
            return self._done(Outcome.RETRY, attempts=claim.attempts, error=str(exc))
        except Exception as exc:  # KeyboardInterrupt/SystemExit still propagate
            error = f"{type(exc).__name__}: {exc}"
            dead = isinstance(exc, PermanentError) or claim.attempts >= self.max_attempts
            self.store.fail(self.consumer, envelope, claim.token, error, dead=dead)
            log.warning("failed consumer=%s key=%s attempt=%s dead=%s",
                        self.consumer, envelope.event_key, claim.attempts, dead)
            return self._done(Outcome.DEAD if dead else Outcome.RETRY,
                              attempts=claim.attempts, error=error)
        self.metrics.observe("handler_seconds", self.consumer, time.monotonic() - started)
        return self._done(Outcome.APPLIED, value, claim.attempts)

    def replay(self, event_key: str) -> Result:
        return self.process(self.store.requeue_dead(self.consumer, event_key))

    def _done(self, outcome: Outcome, value: Any = None, attempts: int = 0,
              error: str | None = None) -> Result:
        self.metrics.inc(outcome.value + "_total", self.consumer)
        return Result(outcome, value, attempts, error)
