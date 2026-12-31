"""Idempotency-Key support for YOUR OWN write APIs.

This is a server-side pattern for your application. It does not describe any
header that Orbistats accepts.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .envelope import EventEnvelope
from .processor import IdempotentProcessor, Outcome
from .store import SQLiteStore, Transaction


@dataclass(frozen=True)
class HttpReply:
    status: int
    body: Any
    replayed: bool = False


class IdempotencyKeyService:
    def __init__(self, store: SQLiteStore, operation: str,
                 handler: Callable[[Transaction, Mapping[str, Any]], Any]):
        self._processor = IdempotentProcessor(
            store, f"http:{operation}",
            lambda tx, env: handler(tx, env.payload), max_attempts=10)

    def execute(self, tenant: str, key: str, body: Mapping[str, Any]) -> HttpReply:
        if not key or len(key) > 255:
            return HttpReply(400, {"error": "Idempotency-Key must be 1-255 characters"})
        if not tenant:
            return HttpReply(401, {"error": "unauthenticated"})
        from .identity import composite_key
        # Tenant is part of the key: two tenants may pick the same string.
        envelope = EventEnvelope("http", composite_key(tenant, key), body)
        result = self._processor.process(envelope)
        if result.outcome is Outcome.APPLIED:
            return HttpReply(201, result.value)
        if result.outcome is Outcome.DUPLICATE:
            return HttpReply(201, result.value, replayed=True)
        if result.outcome is Outcome.CONFLICT:
            return HttpReply(422, {"error": "key reused with a different body"})
        if result.outcome is Outcome.IN_FLIGHT:
            return HttpReply(409, {"error": "request with this key is in progress"})
        if result.outcome is Outcome.RETRY:
            return HttpReply(503, {"error": "temporary failure, retry with same key"})
        return HttpReply(500, {"error": "request failed permanently"})
