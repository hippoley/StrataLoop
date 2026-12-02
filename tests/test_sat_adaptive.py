import unittest
import importlib.util
from strataloop.sat_adaptive import mixed_stream, run, MODES
from strataloop.sat_incremental import verify_witness


class AdaptiveTests(unittest.TestCase):
    def test_new_stream_reproducible_and_mixed(self):
        a = mixed_stream(101)
        self.assertEqual(a, mixed_stream(101))
        self.assertNotEqual(a, mixed_stream(203))
        pairs = [(x, y) for x, y in zip(a, a[1:]) if x["family"] == y["family"]]
        self.assertTrue(any(x["assumptions"] == y["assumptions"] for x, y in pairs))
        self.assertTrue(any(x["assumptions"] != y["assumptions"] for x, y in pairs))

    @unittest.skipUnless(importlib.util.find_spec("pysat"), "optional python-sat")
    def test_all_arms_certified(self):
        tasks = mixed_stream(101, families=2, turns=12)
        for mode in MODES:
            result = run(tasks, mode)
            self.assertEqual(len(result["rows"]), len(tasks))
            self.assertTrue(all(verify_witness(t, r["witness"]) for t, r in zip(tasks, result["rows"])))
            self.assertLessEqual(result["hits"], result["attempts"])
            if mode == "native":
                self.assertEqual(result["attempts"], 0)
            if mode == "same_assumptions":
                self.assertEqual(result["attempts"], result["hits"])
