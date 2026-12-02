import importlib.util
import unittest
from strataloop.sat_incremental import generate_stream, run, verify_witness


class StreamTests(unittest.TestCase):
    def test_stable_and_drift_structure(self):
        for regime in ("stable", "drift"):
            tasks = generate_stream(n=12, families=1, turns=4, regime=regime)
            self.assertEqual(tasks[0]["base"], tasks[1]["base"])
            self.assertEqual(tasks[0]["assumptions"] == tasks[1]["assumptions"], regime == "stable")

    @unittest.skipUnless(importlib.util.find_spec("pysat"), "optional python-sat")
    def test_native_solver_controls(self):
        for regime, expected in (("stable", 3), ("drift", 0), ("independent", 0)):
            tasks = generate_stream(n=12, families=1, turns=4, regime=regime)
            for mode in ("fresh", "incremental", "incremental_cache"):
                result = run(tasks, mode)
                self.assertTrue(all(verify_witness(t, r["witness"]) for t, r in zip(tasks, result["rows"])))
                self.assertEqual(sum(r["cache_hit"] for r in result["rows"]), expected if mode == "incremental_cache" else 0)
                self.assertGreater(result["elapsed_ns"], 0)
