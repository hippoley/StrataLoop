import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path
from strataloop.atomic_knowledge import KnowledgeStore
from strataloop.scoped_sat import digest


class AtomicKnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "state.db"
        self.store = KnowledgeStore(self.path)
        self.base = [[1, 2]]
        self.store.set_context(n=2, base=self.base, assumptions=[1])
        self.receipt = {"schema": "strataloop.scoped-sat.v0.1",
                        "base_sha256": digest({"n": 2, "base": self.base}),
                        "assignment": [1, 1]}

    def test_revocation_between_inspection_and_use(self):
        epoch = self.store.inspect(self.receipt)["epoch"]
        KnowledgeStore(self.path).revoke(self.receipt)
        self.assertEqual(self.store.consume(self.receipt, expected_epoch=epoch, request_id="a")["decision"], "revoked")
        self.assertEqual(self.store.count(), 0)

    def test_context_update_invalidates_old_inspection(self):
        epoch = self.store.inspect(self.receipt)["epoch"]
        self.store.set_context(n=2, base=self.base, assumptions=[2])
        self.assertEqual(self.store.consume(self.receipt, expected_epoch=epoch, request_id="a")["decision"], "stale_epoch")
        self.assertEqual(self.store.count(), 0)

    def test_concurrent_duplicate(self):
        epoch = self.store.inspect(self.receipt)["epoch"]
        barrier = Barrier(2)
        def attempt():
            barrier.wait(timeout=5)
            return self.store.consume(self.receipt, expected_epoch=epoch, request_id="a")["decision"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(attempt) for _ in range(2)]
            self.assertCountEqual([f.result(timeout=10) for f in futures], ["consumed", "already_consumed"])
        self.assertEqual(self.store.count(), 1)

    def test_concurrent_revocation_serializes(self):
        epoch = self.store.inspect(self.receipt)["epoch"]
        barrier = Barrier(2)
        def use():
            barrier.wait(timeout=5)
            return self.store.consume(self.receipt, expected_epoch=epoch, request_id="a")["decision"]
        def revoke():
            barrier.wait(timeout=5)
            self.store.revoke(self.receipt)
        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = pool.submit(use), pool.submit(revoke)
            result = a.result(timeout=10)
            b.result(timeout=10)
        self.assertIn(result, ["consumed", "revoked"])
        self.assertEqual(self.store.count(), int(result == "consumed"))
        self.assertEqual(self.store.consume(self.receipt, expected_epoch=epoch, request_id="b")["decision"], "revoked")

    def test_rollback_of_local_record(self):
        with self.assertRaises(RuntimeError):
            with self.store.transaction() as db:
                db.execute("INSERT INTO consumption VALUES('a',1,'test')")
                raise RuntimeError("injected crash")
        self.assertEqual(self.store.count(), 0)
