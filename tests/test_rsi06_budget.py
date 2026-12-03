import unittest
from strataloop.rsi06_budget import budget_arm


class AdaptiveBudgetTests(unittest.TestCase):
    def setUp(self):
        self.schedule = [([1], [2, 3])] * 9

    @staticmethod
    def decisive(solver, tasks):
        return {"solver": solver, "completed": len(tasks),
                "elapsed_ns": {"g3": 1, "m22": 3, "mgh": 4, "g4": 5}[solver]}

    def test_confidence_skips_and_periodic_recheck(self):
        r = budget_arm("adaptive_budget", self.schedule, self.decisive)
        self.assertEqual([len(g["search"]) for g in r["generations"]],
                         [4, 4, 0, 0, 4, 0, 0, 4, 0])
        self.assertEqual(r["completed"], 18)

    def test_uncertainty_never_skips(self):
        def tied(solver, tasks):
            return {"solver": solver, "completed": len(tasks), "elapsed_ns": 1}
        r = budget_arm("adaptive_budget", self.schedule, tied)
        self.assertTrue(all(len(g["search"]) == 4 for g in r["generations"]))

    def test_fixed_cadence_control(self):
        r = budget_arm("fixed_cadence", self.schedule, self.decisive)
        self.assertEqual([len(g["search"]) for g in r["generations"]],
                         [4, 0, 0, 4, 0, 0, 4, 0, 0])

    def test_deployment_failure_is_reported_not_used_for_selection(self):
        def evaluator(solver, tasks):
            r = self.decisive(solver, tasks)
            if len(tasks) == 2:
                r["completed"] = 0
            return r
        r = budget_arm("adaptive_budget", self.schedule, evaluator)
        self.assertEqual(r["completed"], 0)
        self.assertEqual([len(g["search"]) for g in r["generations"]],
                         [4, 4, 0, 0, 4, 0, 0, 4, 0])

    def test_invalid_mode(self):
        with self.assertRaises(ValueError):
            budget_arm("unknown", self.schedule, self.decisive)
