"""Read client for GET /api/customer/provider-data.

Contract source (read 2026-12-31):
  https://docs.orbistats.com/api-reference/events.html
  https://docs.orbistats.com/getting-started/quickstart.html
The host is issued per environment, so it is always configured by you.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ..errors import PermanentError, TransientError

PATH = "/api/customer/provider-data"


class FeedError(TransientError):
    """Temporary feed failure."""


@dataclass(frozen=True)
class FeedPage:
    cursor: int
    total: int
    messages: list
    feed_source: str | None = None


class _NoRedirect(HTTPRedirectHandler):
    # A redirect could forward the customer key to another host.
    def redirect_request(self, *args, **kwargs):
        return None


class FeedClient:
    def __init__(self, base_url: str, customer_key: str, *,
                 source_name: str | None = None, timeout: float = 10.0,
                 opener: Callable[..., Any] | None = None):
        parsed = urlparse(base_url)
        local = parsed.hostname in ("localhost", "127.0.0.1")
        if parsed.scheme != "https" and not (parsed.scheme == "http" and local):
            raise ValueError("base_url must be https (http only for localhost)")
        if not customer_key:
            raise ValueError("customer_key is required")
        self.base_url = base_url.rstrip("/")
        self._key = customer_key
        self.source_name, self.timeout = source_name, timeout
        self._open = opener or build_opener(_NoRedirect).open

    def __repr__(self) -> str:  # never expose the key
        return f"FeedClient(base_url={self.base_url!r})"

    def fetch(self, since: int = 0, limit: int = 50) -> FeedPage:
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        query: dict[str, Any] = {"since": since, "limit": limit}
        if self.source_name:
            query["sourceName"] = self.source_name
        request = Request(f"{self.base_url}{PATH}?{urlencode(query)}",
                          headers={"X-Customer-Key": self._key,
                                   "Accept": "application/json"})
        try:
            with self._open(request, timeout=self.timeout) as response:
                raw = response.read()
        except HTTPError as exc:
            if exc.code in (408, 429, 500, 502, 503, 504):
                raise FeedError(f"HTTP {exc.code}") from exc
            raise PermanentError(f"HTTP {exc.code}: check key and sourceName") from exc
        except (URLError, TimeoutError, ConnectionError) as exc:
            raise FeedError("network failure") from exc
        try:
            body = json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise FeedError("response was not valid JSON") from exc
        if not isinstance(body, dict) or body.get("ok") is False:
            raise FeedError("feed reported failure")
        cursor, messages = body.get("cursor"), body.get("messages")
        if type(cursor) is not int or not isinstance(messages, list):
            raise PermanentError("unexpected response shape: cursor/messages")
        return FeedPage(cursor, body.get("total", len(messages)), messages,
                        body.get("feedSource"))
