import unittest
import importlib.util
from strataloop.sat_adaptive import run
from strataloop.sat_incremental import verify_witness


class ScopeCompatibilityTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("pysat"), "optional python-sat")
    def test_changed_assumptions_can_preserve_witness(self):
        tasks = [{"id": str(i), "family": "f", "n": 2,
                  "base": [[1], [2]], "assumptions": a}
                 for i, a in enumerate(([1], [2], [1, 2]))]
        exact = run(tasks, "same_assumptions")
        compatible = run(tasks, "compatible_assumptions")
        self.assertEqual(exact["hits"], 0)
        self.assertEqual(compatible["hits"], 2)
        self.assertTrue(all(verify_witness(t, r["witness"])
                            for t, r in zip(tasks, compatible["rows"])))

    @unittest.skipUnless(importlib.util.find_spec("pysat"), "optional python-sat")
    def test_incompatible_witness_is_not_reused(self):
        tasks = [{"id": str(i), "family": "f", "n": 2,
                  "base": [[1]], "assumptions": a}
                 for i, a in enumerate(([2], [-2]))]
        result = run(tasks, "compatible_assumptions")
        self.assertEqual(result["hits"], 0)
        self.assertEqual(result["rows"][1]["witness"], [1, 0])
