"""Poll loop: fetch -> dedupe -> apply -> checkpoint (only after durable)."""
from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field

from ..envelope import EventEnvelope
from ..errors import PermanentError
from ..identity import content_key
from ..processor import IdempotentProcessor, Outcome
from ..retry import RetryPolicy
from ..store import SQLiteStore, Transaction
from .client import FeedClient
from .mapping import entity_of, to_envelope, version_of

log = logging.getLogger("event_dedup.orbistats")


@dataclass
class PollReport:
    fetched: int = 0
    outcomes: Counter = field(default_factory=Counter)
    cursor_before: int = 0
    cursor_after: int = 0
    held: bool = False  # True: cursor not advanced, batch will be re-read


def project(tx: Transaction, envelope: EventEnvelope) -> dict:
    """Default handler: keep the newest state and queue one change notice."""
    data = envelope.payload
    entity = entity_of(data)
    message_id = envelope.metadata.get("message_id")
    changed = tx.apply_if_newer(entity, version_of(data), dict(data),
                                tiebreak=message_id if type(message_id) is int else 0)
    if changed:
        tx.enqueue("event.updated", envelope.event_key,
                   {"orbistatsId": data["orbistatsId"], "status": data.get("status")})
    return {"changed": changed}


class FeedConsumer:
    def __init__(self, client: FeedClient, store: SQLiteStore, *,
                 stream: str = "orbistats:default", handler=project,
                 retry: RetryPolicy | None = None, max_attempts: int = 5):
        self.client, self.store, self.stream = client, store, stream
        self.retry = retry or RetryPolicy()
        self.processor = IdempotentProcessor(store, stream, handler,
                                             max_attempts=max_attempts)

    def poll_once(self, limit: int = 50, **retry_kwargs) -> PollReport:
        since = self.store.get_cursor(self.stream)
        page = self.retry.run(lambda: self.client.fetch(since, limit), **retry_kwargs)
        report = PollReport(fetched=len(page.messages), cursor_before=since,
                            cursor_after=since)
        for message in page.messages:
            try:
                envelope = to_envelope(message, self.stream)
            except (PermanentError, TypeError, ValueError) as exc:
                self._quarantine(message, str(exc))
                report.outcomes["invalid"] += 1
                continue
            result = self.processor.process(envelope)
            report.outcomes[result.outcome.value] += 1
            if not result.safe_to_ack:
                report.held = True
                break  # keep order; already-applied rows dedupe next time
        if not report.held:
            self.store.save_cursor(self.stream, page.cursor)
            report.cursor_after = self.store.get_cursor(self.stream)
        return report

    def _quarantine(self, message, error: str) -> None:
        """Park a malformed message durably so it cannot block the cursor."""
        wrapper = {"raw": message}
        envelope = EventEnvelope(self.stream, content_key(wrapper), wrapper,
                                 event_type="invalid")
        claim = self.store.claim(self.processor.consumer, envelope,
                                 self.processor.worker_id, 30)
        if claim.token:
            self.store.fail(self.processor.consumer, envelope, claim.token,
                            error, dead=True)
        log.warning("quarantined invalid message: %s", error)
