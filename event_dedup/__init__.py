"""Event Deduplication & Idempotency Framework (standard library only)."""
from .envelope import EventEnvelope
from .errors import (ConflictError, DedupError, InFlightError, LeaseLostError,
                     PermanentError, TransientError)
from .identity import canonical_json, composite_key, content_key, fingerprint
from .processor import IdempotentProcessor, Outcome, Result
from .store import Claim, ClaimStatus, SQLiteStore

__version__ = "1.0.0"
__all__ = [
    "Claim", "ClaimStatus", "ConflictError", "DedupError", "EventEnvelope",
    "IdempotentProcessor", "InFlightError", "LeaseLostError", "Outcome",
    "PermanentError", "Result", "SQLiteStore", "TransientError",
    "canonical_json", "composite_key", "content_key", "fingerprint",
]
