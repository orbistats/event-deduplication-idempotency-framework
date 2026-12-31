import io
import json
import pathlib
from urllib.error import HTTPError

from event_dedup import PermanentError, TransientError
from event_dedup.orbistats import FeedClient, FeedConsumer, FeedError, FeedPage

from .helpers import StoreCase

SAMPLE = json.loads((pathlib.Path(__file__).resolve().parents[1]
                     / "samples/synthetic_page.json").read_text())


class Fake:
    def __init__(self, messages=None, cursor=SAMPLE["cursor"]):
        self.page = FeedPage(cursor, 3, SAMPLE["messages"] if messages is None else messages)

    def fetch(self, since=0, limit=50):
        return self.page


class FeedTests(StoreCase):
    def test_redelivery_and_out_of_order(self):
        consumer = FeedConsumer(Fake(), self.store)
        first, second = consumer.poll_once(), consumer.poll_once()
        self.assertEqual(first.outcomes["applied"], 3)
        self.assertEqual(second.outcomes["duplicate"], 3)
        state = json.loads(self.store.query("SELECT state FROM projection")[0][0])
        self.assertEqual(state["score"]["home"], 2)
        self.assertEqual(first.cursor_after, SAMPLE["cursor"])

    def test_cursor_held_on_transient_failure(self):
        def fail(tx, e):
            raise TransientError("db down")

        report = FeedConsumer(Fake(), self.store, handler=fail).poll_once()
        self.assertTrue(report.held)
        self.assertEqual(self.store.get_cursor("orbistats:default"), 0)

    def test_invalid_message_is_quarantined_not_blocking(self):
        report = FeedConsumer(Fake([{"id": 1}], cursor=1), self.store).poll_once()
        self.assertEqual((report.outcomes["invalid"], report.cursor_after), (1, 1))
        self.assertEqual(self.store.stats()["DEAD"], 1)

    def test_request_shape(self):
        seen = {}

        def opener(request, timeout):
            seen["url"], seen["headers"] = request.full_url, dict(request.header_items())
            return io.BytesIO(json.dumps(SAMPLE).encode())

        page = FeedClient("https://example.invalid", "k", opener=opener).fetch(7, 10)
        self.assertEqual(seen["url"], "https://example.invalid/api/customer/"
                                      "provider-data?since=7&limit=10")
        self.assertEqual(seen["headers"]["X-customer-key"], "k")
        self.assertEqual(page.cursor, SAMPLE["cursor"])

    def test_error_classes_and_safety(self):
        def status(code):
            def opener(request, timeout):
                raise HTTPError(request.full_url, code, "x", {}, None)
            return FeedClient("https://example.invalid", "secret", opener=opener)

        with self.assertRaises(FeedError):
            status(500).fetch()
        with self.assertRaises(PermanentError):
            status(401).fetch()
        self.assertNotIn("secret", repr(status(500)))
        with self.assertRaises(ValueError):
            FeedClient("http://example.invalid", "k")
