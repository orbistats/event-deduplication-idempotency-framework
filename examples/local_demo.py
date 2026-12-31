"""Redelivery and out-of-order demo on synthetic data. No network."""
import json
import tempfile

from _path import ROOT
from event_dedup import SQLiteStore
from event_dedup.orbistats import FeedConsumer, FeedPage

sample = json.loads((ROOT / "samples/synthetic_page.json").read_text())


class SampleClient:
    def fetch(self, since=0, limit=50):
        return FeedPage(sample["cursor"], sample["total"], sample["messages"])


with tempfile.TemporaryDirectory() as tmp:
    store = SQLiteStore(f"{tmp}/demo.db")
    consumer = FeedConsumer(SampleClient(), store)
    for round_no in (1, 2):
        report = consumer.poll_once()
        print(f"poll {round_no}: {dict(report.outcomes)}")
    state = store.query("SELECT state FROM projection")[0][0]
    print("final score:", json.loads(state)["score"])
    print("stats:", store.stats())
