"""Orbistats customer-feed adapter (integration example, not an official SDK)."""
from .client import FeedClient, FeedError, FeedPage
from .consumer import FeedConsumer, PollReport
from .mapping import to_envelope

__all__ = ["FeedClient", "FeedConsumer", "FeedError", "FeedPage", "PollReport", "to_envelope"]
