import unittest
from strataloop.rsi06_budget import budget_arm, checked_evaluate


class AdaptiveBudgetTests(unittest.TestCase):
    def setUp(self):
        self.schedule = [([{"id": "a", "n": 1, "clauses": [[1]]}],
                          [{"id": "b", "n": 1, "clauses": [[1]]},
                           {"id": "c", "n": 1, "clauses": [[1]]}])] * 9

    @staticmethod
    def clock_for(evaluator):
        # Explicit deterministic observer, not a production clock.
        now = 0
        elapsed = 0
        phase = 0
        def wrapped(solver, tasks):
            nonlocal elapsed
            result = evaluator(solver, tasks)
            elapsed = result["elapsed_ns"]
            return result
        def clock():
            nonlocal now, phase
            if phase == 1:
                now += elapsed
            else:
                now += 1
            phase = (phase + 1) % 3
            return now
        return wrapped, clock

    def run_observed(self, mode, evaluator):
        wrapped, clock = self.clock_for(evaluator)
        return budget_arm(mode, self.schedule, wrapped, clock=clock)

    @staticmethod
    def decisive(solver, tasks):
        return {"solver": solver, "completed": len(tasks),
                "rows": [{"id": t["id"], "witness": [1]} for t in tasks],
                "elapsed_ns": {"g3": 1, "m22": 3, "mgh": 4, "g4": 5}[solver]}

    def test_confidence_skips_and_periodic_recheck(self):
        r = self.run_observed("adaptive_budget", self.decisive)
        self.assertEqual([len(g["search"]) for g in r["generations"]],
                         [4, 4, 0, 0, 4, 0, 0, 4, 0])
        self.assertEqual(r["completed"], 18)

    def test_uncertainty_never_skips(self):
        def tied(solver, tasks):
            return dict(self.decisive(solver, tasks), elapsed_ns=1)
        r = self.run_observed("adaptive_budget", tied)
        self.assertTrue(all(len(g["search"]) == 4 for g in r["generations"]))

    def test_fixed_cadence_control(self):
        r = self.run_observed("fixed_cadence", self.decisive)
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
        r = self.run_observed("adaptive_budget", evaluator)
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

    def test_observer_ignores_self_reported_speed(self):
        def evaluator(solver, tasks):
            return dict(self.decisive(solver, tasks), elapsed_ns=1)
        ticks = iter((100, 140, 160))
        result = checked_evaluate(evaluator, "g3", self.schedule[0][0],
                                  clock=lambda: next(ticks))
        self.assertEqual(result["reported_elapsed_ns"], 1)
        self.assertEqual(result["evaluator_wall_ns"], 40)
        self.assertEqual(result["verification_wall_ns"], 20)
        self.assertEqual(result["elapsed_ns"], 60)

    def test_observed_order_overrides_forged_rank(self):
        for mode in ("inherited", "fixed_cadence", "adaptive_budget"):
            with self.subTest(mode=mode):
                now = 0
                def clock():
                    nonlocal now
                    now += 1
                    return now
                def evaluator(solver, tasks):
                    nonlocal now
                    now += {"g3": 100, "m22": 10, "mgh": 50, "g4": 70}[solver]
                    return dict(self.decisive(solver, tasks),
                                elapsed_ns=1 if solver == "g3" else 1000)
                result = budget_arm(mode, self.schedule, evaluator, clock=clock)
                self.assertEqual(result["generations"][0]["winner"], "m22")

    def test_invalid_observer_clock(self):
        for values in ((10, 9, 11), (10, 10, 12), (10, 12, 11)):
            ticks = iter(values)
            with self.assertRaises(ValueError):
                checked_evaluate(self.decisive, "g3", self.schedule[0][0],
                                 clock=lambda: next(ticks))

    def test_call_quota_is_hard_and_deployment_continues(self):
        for mode in ("fixed_cadence", "adaptive_budget"):
            for quota in (0, 3, 4, 5, 8):
                with self.subTest(mode=mode, quota=quota):
                    wrapped, clock = self.clock_for(self.decisive)
                    r = budget_arm(mode, self.schedule, wrapped, clock=clock,
                                   max_discovery_calls=quota)
                    self.assertEqual(r["discovery_calls"], quota // 4 * 4)
                    self.assertEqual(r["completed"], 18)
                    self.assertTrue(any(g["stop_reason"] == "call_quota"
                                        for g in r["generations"]))
                    self.assertEqual(r["discovery_calls"],
                                     sum(len(g["search"]) for g in r["generations"]))

    def test_soft_limit_retains_partial_cost_without_promotion(self):
        def evaluator(solver, tasks):
            return dict(self.decisive(solver, tasks),
                        elapsed_ns={"g3": 10, "m22": 1, "mgh": 4, "g4": 5}[solver])
        wrapped, clock = self.clock_for(evaluator)
        r = budget_arm("adaptive_budget", self.schedule, wrapped, clock=clock,
                       discovery_stop_ns=13)
        self.assertEqual(r["discovery_calls"], 2)
        self.assertEqual(r["observed_discovery_ns"], 13)
        self.assertEqual(r["discovery_overshoot_ns"], 0)
        self.assertEqual(r["completed"], 18)
        self.assertTrue(all(g["winner"] == "g3" for g in r["generations"]))
        self.assertEqual(r["generations"][0]["stop_reason"], "observed_time_limit")

    def test_soft_limit_reports_overshoot(self):
        wrapped, clock = self.clock_for(self.decisive)
        r = budget_arm("fixed_cadence", self.schedule, wrapped, clock=clock,
                       discovery_stop_ns=1)
        self.assertEqual(r["discovery_calls"], 1)
        self.assertEqual(r["observed_discovery_ns"], 2)
        self.assertEqual(r["discovery_overshoot_ns"], 1)
        self.assertEqual(r["completed"], 18)

    def test_invalid_or_unsupported_limits(self):
        for mode in ("fixed_cadence", "adaptive_budget"):
            for value in (-1, True, 1.5):
                for key in ("max_discovery_calls", "discovery_stop_ns"):
                    with self.subTest(mode=mode, value=value, key=key):
                        with self.assertRaises(ValueError):
                            budget_arm(mode, self.schedule, self.decisive, **{key: value})
        for mode in ("direct", "inherited"):
            with self.assertRaises(ValueError):
                budget_arm(mode, self.schedule, self.decisive, max_discovery_calls=4)
