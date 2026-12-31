"""Transport-independent event envelope."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .identity import canonical_json, fingerprint


@dataclass(frozen=True)
class EventEnvelope:
    source: str
    event_key: str
    payload: Mapping[str, Any]
    event_type: str = "generic"
    schema_version: int = 1
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        for name in ("source", "event_key", "event_type"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
            if len(value) > 512:
                raise ValueError(f"{name} is longer than 512 characters")
        if not isinstance(self.payload, Mapping):
            raise TypeError("payload must be a mapping")
        canonical_json(self.payload)  # fail early on non-JSON values

    @property
    def fingerprint(self) -> str:
        # Delivery metadata is excluded: a redelivery must hash identically.
        return fingerprint({"type": self.event_type, "schema": self.schema_version,
                            "payload": self.payload})

    def to_json(self) -> str:
        return canonical_json({
            "source": self.source, "event_key": self.event_key,
            "payload": self.payload, "event_type": self.event_type,
            "schema_version": self.schema_version, "metadata": self.metadata})

    @classmethod
    def from_json(cls, text: str) -> "EventEnvelope":
        import json
        return cls(**json.loads(text))
