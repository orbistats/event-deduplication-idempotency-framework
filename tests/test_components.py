import contextlib
import io
import pathlib
import unittest

from event_dedup import IdempotentProcessor, TransientError
from event_dedup.__main__ import main
from event_dedup.bloom import BloomFilter
from event_dedup.idempotency_key import IdempotencyKeyService
from event_dedup.outbox import OutboxRelay
from event_dedup.retry import RetryPolicy
from event_dedup.schema import SCHEMA
from event_dedup.window import SlidingWindow

from .helpers import Clock, StoreCase, event


class ComponentTests(StoreCase):
    def test_apply_if_newer(self):
        def handler(tx, e):
            return tx.apply_if_newer("m1", e.payload["v"], e.payload)

        p = IdempotentProcessor(self.store, "c", handler)
        self.assertTrue(p.process(event("a", v=2)).value)
        self.assertFalse(p.process(event("b", v=1)).value)
        self.assertEqual(self.store.get_state("m1"), {"v": 2})

    def test_outbox_retries_after_lease(self):
        p = IdempotentProcessor(self.store, "c",
                                lambda tx, e: tx.enqueue("t", e.event_key, {}))
        p.process(event())
        sent, broken = [], [True]

        def publish(topic, message_id, payload):
            if broken[0]:
                raise ConnectionError
            sent.append(message_id)

        relay = OutboxRelay(self.store, publish, lease_seconds=10)
        self.assertEqual(relay.run_once(), (0, 1))
        broken[0] = False
        self.assertEqual(relay.run_once(), (0, 0))
        self.clock.now += 11
        self.assertEqual(relay.run_once(), (1, 0))
        self.assertEqual(sent, ["evt-1"])

    def test_idempotency_key_replay_conflict_and_tenants(self):
        calls = []
        service = IdempotencyKeyService(self.store, "op",
                                        lambda tx, b: calls.append(1) or len(calls))
        first = service.execute("t1", "k", {"a": 1})
        again = service.execute("t1", "k", {"a": 1})
        self.assertEqual((first.body, again.body, again.replayed), (1, 1, True))
        self.assertEqual(service.execute("t1", "k", {"a": 2}).status, 422)
        self.assertEqual(service.execute("t2", "k", {"a": 1}).body, 2)
        self.assertEqual(service.execute("t1", "", {}).status, 400)

    def test_cursor_only_moves_forward(self):
        self.store.save_cursor("s", 10)
        self.store.save_cursor("s", 5)
        self.assertEqual(self.store.get_cursor("s"), 10)

    def test_cli_stats(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--db", self.path, "stats"]), 0)
        self.assertIn('"DONE": 0', out.getvalue())

    def test_schema_copy_matches_sql_file(self):
        path = pathlib.Path(__file__).resolve().parents[1] / "sql/schema.sql"
        self.assertEqual(path.read_text().split("\n", 1)[1], SCHEMA)


class PureTests(unittest.TestCase):
    def test_retry_is_bounded(self):
        calls, sleeps = [], []

        def fail():
            calls.append(1)
            raise TransientError

        with self.assertRaises(TransientError):
            RetryPolicy(max_attempts=3).run(fail, sleep=sleeps.append, rand=lambda: 1.0)
        self.assertEqual((len(calls), sleeps), (3, [0.1, 0.2]))

    def test_bloom_has_no_false_negatives(self):
        bloom = BloomFilter(1000, 0.01)
        for i in range(1000):
            bloom.add(f"k{i}")
        self.assertTrue(all(f"k{i}" in bloom for i in range(1000)))
        self.assertLess(sum(f"x{i}" in bloom for i in range(2000)), 100)

    def test_window_expiry_and_bound(self):
        clock = Clock()
        window = SlidingWindow(10, 2, clock=clock)
        self.assertFalse(window.seen("a"))
        self.assertTrue(window.seen("a"))
        clock.now += 11
        self.assertFalse(window.seen("a"))
        window.seen("b")
        window.seen("c")
        self.assertEqual(len(window), 2)
