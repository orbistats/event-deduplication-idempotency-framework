"""Map a documented feed message to an EventEnvelope and a projection version."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from ..envelope import EventEnvelope
from ..errors import PermanentError
from ..identity import composite_key, content_key

DATE_FORMAT = "%d.%m.%Y, %H:%M:%S"  # documented as day-first strings


def to_envelope(message: Mapping[str, Any], stream: str) -> EventEnvelope:
    """Identity = (stream, message id). Content = the `data` object only.

    `id` is a feed record id, not a match id. The docs do not state that it
    stays the same on redelivery, so verify that in your sandbox.
    """
    data = message.get("data") if isinstance(message, Mapping) else None
    if not isinstance(data, Mapping):
        raise PermanentError("message.data is missing or not an object")
    message_id = message.get("id")
    if type(message_id) is int:
        key = composite_key(stream, message_id)
    else:
        key = content_key({"stream": stream, "data": data})
    return EventEnvelope(
        source=stream, event_key=key, payload=dict(data),
        event_type=str(data.get("dataType") or "unknown"),
        metadata={"message_id": message_id, "createdAt": message.get("createdAt")})


def version_of(data: Mapping[str, Any]) -> int:
    """Sortable version from data.lastUpdate (no timezone is documented)."""
    try:
        parsed = datetime.strptime(data["lastUpdate"], DATE_FORMAT)
    except (KeyError, TypeError, ValueError) as exc:
        raise PermanentError("data.lastUpdate missing or not day-first format") from exc
    return int(parsed.replace(tzinfo=timezone.utc).timestamp())


def entity_of(data: Mapping[str, Any]) -> str:
    """Livescore and odds rows are projected separately."""
    event_id = data.get("orbistatsId")
    if not isinstance(event_id, str) or not event_id:
        raise PermanentError("data.orbistatsId is missing")
    return composite_key(event_id, str(data.get("dataType") or "unknown"))
