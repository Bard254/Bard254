import concurrent.futures
import tempfile
import unittest
from pathlib import Path
from workflow import Conflict, JobStore, SimulatedProvider, StaleLease, run_worker
from evaluate import attempt_key, evaluate


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.jobs = Path(self.root.name) / 'jobs.db'
        self.effects = Path(self.root.name) / 'effects.db'
        self.store = JobStore(self.jobs)
        self.provider = SimulatedProvider(self.effects)
        self.store.submit('j', {'amount': 100, 'currency': 'USD'})

    def test_canonical_duplicate_submission(self):
        self.assertFalse(self.store.submit('j', {'currency': 'USD', 'amount': 100}))

    def test_conflicting_submission(self):
        with self.assertRaises(Conflict):
            self.store.submit('j', {'amount': 50})

    def test_missing_id_rejected(self):
        with self.assertRaises(ValueError):
            self.store.submit('', {})

    def test_one_active_lease(self):
        first = self.store.claim(0)
        self.assertIsNotNone(first)
        self.assertIsNone(self.store.claim(1))

    def test_expiry_and_monotonic_fence(self):
        a = self.store.claim(0, ttl=3)
        b = self.store.claim(3, ttl=3)
        self.assertGreater(b.fence, a.fence)
        with self.assertRaises(StaleLease):
            self.store.complete(a, {}, 3)
        self.store.complete(b, {'ok': True}, 3)
        self.assertEqual(self.store.get('j')['state'], 'done')

    def test_expired_lease_without_reclaim(self):
        a = self.store.claim(0, ttl=3)
        with self.assertRaises(StaleLease):
            self.store.complete(a, {}, 3)

    def test_retry_delay(self):
        a = self.store.claim(0)
        self.store.retry(a, 0, delay=2)
        self.assertIsNone(self.store.claim(1))
        self.assertGreater(self.store.claim(2).fence, a.fence)

    def test_stale_worker_cannot_retry_new_lease(self):
        a = self.store.claim(0, ttl=3)
        self.store.claim(3)
        with self.assertRaises(StaleLease):
            self.store.retry(a, 3)

    def test_concurrent_claim(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            leases = list(pool.map(lambda _: self.store.claim(0), range(16)))
        self.assertEqual(sum(lease is not None for lease in leases), 1)

    def test_concurrent_idempotent_effect(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.provider.execute('key', {'n': 1}), range(16)))
        self.assertTrue(all(r == results[0] for r in results))
        self.assertEqual(self.provider.effect_count(), 1)

    def test_provider_rejects_conflicting_payload(self):
        self.provider.execute('key', {'n': 1})
        with self.assertRaises(Conflict):
            self.provider.execute('key', {'n': 2})

    def test_response_lost_after_commit(self):
        self.assertEqual(run_worker(self.store, self.provider, 0, timeout=True), 'retry')
        self.assertEqual(self.provider.effect_count(), 1)
        self.assertEqual(run_worker(self.store, self.provider, 1), 'done')
        self.assertEqual(self.provider.effect_count(), 1)

    def test_crash_recovery_from_reopened_databases(self):
        lease = self.store.claim(0, ttl=2)
        self.provider.execute(lease.job_id, lease.payload)
        store, provider = JobStore(self.jobs), SimulatedProvider(self.effects)
        self.assertEqual(run_worker(store, provider, 2), 'done')
        self.assertEqual(provider.effect_count(), 1)

    def test_done_is_not_claimable(self):
        run_worker(self.store, self.provider, 0)
        self.assertIsNone(self.store.claim(100))

    def test_future_submission(self):
        run_worker(self.store, self.provider, 0)
        self.store.submit('future', {}, now=100)
        self.assertIsNone(self.store.claim(99))
        self.assertEqual(self.store.claim(100).job_id, 'future')

    def test_invalid_ttl_and_delay(self):
        with self.assertRaises(ValueError):
            self.store.claim(0, ttl=0)
        a = self.store.claim(0)
        with self.assertRaises(ValueError):
            self.store.retry(a, 0, delay=-1)

    def test_reference_passes_independent_cases(self):
        self.assertEqual(evaluate()['passed'], 2)

    def test_defective_per_attempt_key_fails_both(self):
        result = evaluate(attempt_key)
        self.assertEqual(result['passed'], 0)
        self.assertEqual([c['effects'] for c in result['cases']], [2, 2])


if __name__ == '__main__':
    unittest.main()
