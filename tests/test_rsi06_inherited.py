import unittest
from strataloop.rsi06_inherited import run_arm


class InheritedDiscoveryTests(unittest.TestCase):
    def test_inheritance_and_no_deployment_feedback(self):
        def evaluator(solver, tasks):
            return {"solver": solver, "completed": len(tasks),
                    "elapsed_ns": {"g3": 9, "m22": 2, "mgh": 5, "g4": 6}[solver]}
        schedule = [([1], [2, 3])] * 6
        r = run_arm("inherited", schedule, evaluator)
        self.assertEqual(r["completed"], 12)
        self.assertEqual(len(r["generations"]), 6)
        for a, b in zip(r["generations"], r["generations"][1:]):
            self.assertEqual(a["next_state"], b["prior"])
        self.assertEqual(sum(v[1] for v in r["generations"][-1]["next_state"].values()), 12)
        self.assertEqual(r["generations"][1]["candidates"][0], "m22")

    def test_frozen_controls(self):
        def evaluator(solver, tasks):
            return {"solver": solver, "completed": len(tasks), "elapsed_ns": 1}
        for mode, count in (("direct", 0), ("frozen_pair", 2), ("exhaustive", 4)):
            r = run_arm(mode, [([1], [2])] * 6, evaluator)
            self.assertTrue(all(len(g["search"]) == count for g in r["generations"]))
            self.assertTrue(all(g["prior"] == g["next_state"] for g in r["generations"]))

    def test_incomplete_candidate_not_selected(self):
        def evaluator(solver, tasks):
            return {"solver": solver, "completed": 0 if solver == "g3" else len(tasks),
                    "elapsed_ns": 1 if solver == "g3" else 10}
        r = run_arm("inherited", [([1], [2])], evaluator)
        self.assertEqual(r["generations"][0]["winner"], "m22")
