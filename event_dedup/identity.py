"""Deterministic event identity and payload fingerprints.

Identity answers "is this the same event?".
Fingerprint answers "is the content the same too?".
"""
from __future__ import annotations

import hashlib
import json
import math
import unicodedata
from typing import Any, Iterable, Mapping, Sequence


def _normalise(value: Any) -> Any:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("NaN and Infinity cannot be fingerprinted")
        return value
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("object keys must be strings (1 and '1' would collide)")
            new_key = unicodedata.normalize("NFC", key)
            if new_key in out:
                raise ValueError(f"keys collide after normalisation: {new_key!r}")
            out[new_key] = _normalise(item)
        return out
    if isinstance(value, (list, tuple)):
        return [_normalise(item) for item in value]
    raise TypeError(f"unsupported type for canonical JSON: {type(value).__name__}")


def canonical_json(value: Any) -> str:
    """Stable JSON: sorted keys, no whitespace, NFC strings, no NaN."""
    return json.dumps(_normalise(value), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def fingerprint(value: Any, *, ignore: Iterable[str] = ()) -> str:
    """SHA-256 of canonical JSON. `ignore` drops volatile TOP-LEVEL fields."""
    if ignore and isinstance(value, Mapping):
        skip = set(ignore)
        value = {k: v for k, v in value.items() if k not in skip}
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def composite_key(*parts: Any) -> str:
    """Key from several fields.

    Parts are JSON-encoded as a list, never string-joined, so that
    ("ab", "c") and ("a", "bc") stay different.
    """
    if not parts:
        raise ValueError("at least one part is required")
    if any(p is None or p == "" for p in parts):
        raise ValueError("identity parts must not be empty")
    return "cmp:" + fingerprint(list(parts))


def content_key(payload: Mapping[str, Any], fields: Sequence[str] | None = None,
                *, ignore: Iterable[str] = ()) -> str:
    """Content-derived key for sources that give no stable identifier.

    Trade-off: two genuinely separate events with identical content collapse
    into one. Include a source sequence or occurrence time when one exists.
    """
    if fields is not None:
        missing = [f for f in fields if f not in payload]
        if missing:
            raise KeyError(f"missing identity fields: {missing}")
        payload = {f: payload[f] for f in fields}
    return "cnt:" + fingerprint(payload, ignore=ignore)
