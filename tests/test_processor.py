import threading

from event_dedup import IdempotentProcessor, Outcome, PermanentError, TransientError

from .helpers import StoreCase, credit, event


class ProcessorTests(StoreCase):
    def make(self, handler=credit, **kwargs):
        return IdempotentProcessor(self.store, "billing", handler, **kwargs)

    def rows(self):
        return self.store.query("SELECT COUNT(*) FROM ledger")[0][0]

    def test_effect_happens_once(self):
        p = self.make()
        self.assertEqual(p.process(event()).outcome, Outcome.APPLIED)
        again = p.process(event())
        self.assertEqual((again.outcome, again.value), (Outcome.DUPLICATE, {"ok": True}))
        self.assertEqual(self.rows(), 1)

    def test_consumers_are_independent(self):
        self.make().process(event())
        other = IdempotentProcessor(self.store, "audit", credit)
        self.assertEqual(other.process(event()).outcome, Outcome.APPLIED)

    def test_conflicting_content_is_not_applied(self):
        p = self.make()
        p.process(event(amount=5))
        self.assertEqual(p.process(event(amount=500)).outcome, Outcome.CONFLICT)
        p.process(event(amount=500))
        self.assertEqual((self.rows(), self.store.stats()["conflicts"]), (1, 1))

    def test_failed_handler_rolls_back_then_retries(self):
        calls = []

        def flaky(tx, envelope):
            credit(tx, envelope)
            calls.append(1)
            if len(calls) == 1:
                raise TransientError("boom")

        p = self.make(flaky)
        self.assertEqual(p.process(event()).outcome, Outcome.RETRY)
        self.assertEqual(self.rows(), 0)
        self.assertEqual(p.process(event()).outcome, Outcome.APPLIED)
        self.assertEqual(self.rows(), 1)

    def test_permanent_error_dead_letters_and_replays(self):
        broken = [True]

        def handler(tx, envelope):
            if broken[0]:
                raise PermanentError("bad payload")
            return credit(tx, envelope)

        p = self.make(handler)
        self.assertEqual(p.process(event()).outcome, Outcome.DEAD)
        self.assertEqual(p.process(event()).outcome, Outcome.DEAD)
        self.assertEqual(len(self.store.dead_letters("billing")), 1)
        broken[0] = False
        self.assertEqual(p.replay("evt-1").outcome, Outcome.APPLIED)
        self.assertEqual(self.store.dead_letters("billing"), [])

    def test_attempt_budget(self):
        def fail(tx, envelope):
            raise TransientError("down")

        p = self.make(fail, max_attempts=3)
        outcomes = [p.process(event()).outcome for _ in range(3)]
        self.assertEqual(outcomes, [Outcome.RETRY, Outcome.RETRY, Outcome.DEAD])

    def test_crashed_worker_is_taken_over(self):
        self.store.claim("billing", event(), "crashed", 30)
        p = self.make()
        self.assertEqual(p.process(event()).outcome, Outcome.IN_FLIGHT)
        self.clock.now += 31
        self.assertEqual(p.process(event()).outcome, Outcome.APPLIED)

    def test_repeated_crashes_reach_dead_letter(self):
        for _ in range(2):
            self.store.claim("billing", event(), "crash", 30)
            self.clock.now += 31
        self.assertEqual(self.make(max_attempts=2).process(event()).outcome, Outcome.DEAD)
        self.assertEqual(self.rows(), 0)

    def test_stale_token_cannot_commit(self):
        from event_dedup import LeaseLostError
        old = self.store.claim("billing", event(), "A", 30)
        self.clock.now += 31
        self.store.claim("billing", event(), "B", 30)
        with self.assertRaises(LeaseLostError):
            self.store.execute("billing", "evt-1", old.token, lambda tx: credit(tx, event()))
        self.assertEqual(self.rows(), 0)

    def test_handler_cannot_commit(self):
        def sneaky(tx, envelope):
            credit(tx, envelope)
            tx.execute("COMMIT")

        self.assertEqual(self.make(sneaky).process(event()).outcome, Outcome.RETRY)
        self.assertEqual(self.rows(), 0)

    def test_concurrent_deliveries_apply_once(self):
        p, results, errors = self.make(), [], []

        def run():
            try:
                results.append(p.process(event()).outcome)
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=run) for _ in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(results.count(Outcome.APPLIED), 1)
        self.assertEqual(self.rows(), 1)

    def test_purge_reopens_the_key(self):
        p = self.make()
        p.process(event())
        self.clock.now += 100
        self.assertEqual(self.store.purge(50), 1)
        self.assertEqual(p.process(event()).outcome, Outcome.APPLIED)
        self.assertEqual(self.rows(), 2)

    def test_metrics_render(self):
        p = self.make()
        p.process(event())
        p.process(event())
        self.assertIn('event_dedup_duplicate_total{consumer="billing"} 1', p.metrics.render())
