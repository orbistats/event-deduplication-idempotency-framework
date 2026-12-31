"""Poll your real Orbistats feed. Needs ORBISTATS_BASE_URL and ORBISTATS_KEY."""
import os
import sys
import time

from _path import ROOT  # noqa: F401
from event_dedup import SQLiteStore
from event_dedup.orbistats import FeedClient, FeedConsumer

base, key = os.environ.get("ORBISTATS_BASE_URL"), os.environ.get("ORBISTATS_KEY")
if not base or not key:
    sys.exit("Set ORBISTATS_BASE_URL and ORBISTATS_KEY (values issued by Orbistats).")

consumer = FeedConsumer(FeedClient(base, key), SQLiteStore("orbistats.db"))
try:
    while True:
        report = consumer.poll_once(limit=10)
        print(f"fetched={report.fetched} {dict(report.outcomes)} cursor={report.cursor_after}")
        time.sleep(5 if report.fetched == 0 or report.held else 1)
except KeyboardInterrupt:
    print("stopped")
