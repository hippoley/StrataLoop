import unittest
from strataloop.sat_discovery import experiment, measure, workload


class SATDiscoveryTests(unittest.TestCase):
    def test_real_solver_probe_and_reserved_holdout(self):
        result = experiment()
        self.assertEqual(result["discovery"]["survivors"], ["conditional_reuse"])
        self.assertEqual(result["status"], "SUPPORTED_IN_SCOPE")
        self.assertEqual(result["spent_units"], 4)
        for name in ("stable", "shift"):
            a, b = result["observations"][name], result["audit"][name]
            self.assertNotEqual(a["cohort_sha256"], b["cohort_sha256"])
            self.assertEqual(a["outcome"], name == "stable")
            self.assertEqual(b["outcome"], name == "stable")
            for report in (a, b):
                for arm in report["arms"].values():
                    self.assertEqual(len(arm["rows"]), len(report["tasks"]))
                    self.assertGreater(arm["observed_wall_ns"], 0)

    def test_insufficient_budget_does_not_claim_discovery(self):
        for budget in range(4):
            with self.subTest(budget=budget):
                r = experiment(budget)
                self.assertEqual(r["status"], "UNRESOLVED")
                self.assertFalse(r["audit"])
                self.assertLessEqual(r["spent_units"], budget)

    def test_shift_costs_more_than_fresh(self):
        r = measure(workload(3101, True))
        self.assertGreater(r["arms"]["reuse"]["literal_inspections"],
                           r["arms"]["fresh"]["literal_inspections"])
        self.assertFalse(r["outcome"])

    def test_invalid_budget(self):
        for budget in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                experiment(budget)
