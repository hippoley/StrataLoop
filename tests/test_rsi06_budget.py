import unittest
from strataloop.rsi06_budget import budget_arm


class AdaptiveBudgetTests(unittest.TestCase):
    def setUp(self):
        self.schedule = [([{"id": "a", "n": 1, "clauses": [[1]]}],
                          [{"id": "b", "n": 1, "clauses": [[1]]},
                           {"id": "c", "n": 1, "clauses": [[1]]}])] * 9

    @staticmethod
    def decisive(solver, tasks):
        return {"solver": solver, "completed": len(tasks),
                "rows": [{"id": t["id"], "witness": [1]} for t in tasks],
                "elapsed_ns": {"g3": 1, "m22": 3, "mgh": 4, "g4": 5}[solver]}

    def test_confidence_skips_and_periodic_recheck(self):
        r = budget_arm("adaptive_budget", self.schedule, self.decisive)
        self.assertEqual([len(g["search"]) for g in r["generations"]],
                         [4, 4, 0, 0, 4, 0, 0, 4, 0])
        self.assertEqual(r["completed"], 18)

    def test_uncertainty_never_skips(self):
        def tied(solver, tasks):
            return dict(self.decisive(solver, tasks), elapsed_ns=1)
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
                for row in r["rows"]:
                    row["witness"] = None
            return r
        r = budget_arm("adaptive_budget", self.schedule, evaluator)
        self.assertEqual(r["completed"], 0)
        self.assertEqual([len(g["search"]) for g in r["generations"]],
                         [4, 4, 0, 0, 4, 0, 0, 4, 0])

    def test_invalid_mode(self):
        with self.assertRaises(ValueError):
            budget_arm("unknown", self.schedule, self.decisive)

    def test_malformed_metrics_fail_closed_in_every_arm(self):
        for mode in ("direct", "inherited", "fixed_cadence", "adaptive_budget"):
            for patch in ({"elapsed_ns": -1}, {"elapsed_ns": 0},
                          {"elapsed_ns": float("nan")}, {"elapsed_ns": True},
                          {"completed": -1}, {"completed": 99},
                          {"completed": True}, {"solver": "wrong"}):
                with self.subTest(mode=mode, patch=patch):
                    def evaluator(solver, tasks):
                        return dict(self.decisive(solver, tasks), **patch)
                    with self.assertRaises(ValueError):
                        budget_arm(mode, self.schedule, evaluator)

    def test_forged_certificates_rejected_in_all_arms(self):
        for mode in ("direct", "inherited", "fixed_cadence", "adaptive_budget"):
            for attack in ("missing", "wrong", "duplicate", "unknown",
                           "count", "mutate", "bool", "extra"):
                with self.subTest(mode=mode, attack=attack):
                    def evaluator(solver, tasks):
                        r = self.decisive(solver, tasks)
                        if attack == "missing":
                            del r["rows"]
                        elif attack == "wrong":
                            r["rows"][0]["witness"] = [0]
                        elif attack == "duplicate":
                            r["rows"].append(dict(r["rows"][0]))
                        elif attack == "unknown":
                            r["rows"][0]["id"] = "unknown"
                        elif attack == "count":
                            r["rows"][0]["witness"] = None
                        elif attack == "mutate":
                            tasks[0]["clauses"] = [[-1]]
                            r["rows"][0]["witness"] = [0]
                        elif attack == "bool":
                            r["rows"][0]["witness"] = [True]
                        elif attack == "extra":
                            r["rows"][0]["witness"] = [1, 1]
                        return r
                    with self.assertRaises(ValueError):
                        budget_arm(mode, self.schedule, evaluator)

    def test_duplicate_id_with_equal_row_count(self):
        def evaluator(solver, tasks):
            r = self.decisive(solver, tasks)
            if len(tasks) == 2:
                r["rows"][1] = dict(r["rows"][0])
            return r
        with self.assertRaises(ValueError):
            budget_arm("direct", self.schedule, evaluator)
