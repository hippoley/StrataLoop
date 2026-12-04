import unittest
from strataloop.sat_law_induction import fit, predict, experiment, workload


class LawInductionTests(unittest.TestCase):
    def test_threshold_is_induced_not_preselected(self):
        for threshold in (2, 3, 4):
            rows = [{"period": p, "beneficial": p >= threshold}
                    for p in range(1, 6)]
            result = fit(rows)
            self.assertEqual(result["rule"], {"kind": "threshold",
                             "threshold": threshold, "increasing": True})
            self.assertEqual(result["training_errors"], 0)

    def test_constant_and_ambiguous_rules(self):
        r = fit([{"period": 1, "beneficial": False},
                 {"period": 2, "beneficial": False}])
        self.assertEqual(r["rule"], {"kind": "constant", "value": False})
        self.assertGreater(r["equally_good"], 1)

    def test_contradictory_evidence_is_not_hidden(self):
        r = fit([{"period": 2, "beneficial": False},
                 {"period": 2, "beneficial": True}])
        self.assertEqual(r["training_errors"], 1)

    def test_frozen_cross_regime_audit(self):
        r = experiment()
        self.assertEqual(len(r["training"]), 8)
        self.assertEqual(len(r["audit"]), 8)
        self.assertEqual(r["fit"], fit(r["training"]))
        train = {x["evidence"]["cohort_sha256"] for x in r["training"]}
        audit = {x["evidence"]["cohort_sha256"] for x in r["audit"]}
        self.assertFalse(train & audit)
        self.assertTrue(all(x["regime"] == "one_bit" and x["n"] == 7
                            for x in r["audit"]))
        rule = r["fit"]["rule"]
        self.assertEqual(len(r["counterexamples"]),
                         sum(predict(rule, x["period"]) != x["beneficial"]
                             for x in r["audit"]))
        if r["counterexamples"]:
            self.assertEqual(r["status"], "FALSIFIED_ON_HOLDOUT")
        self.assertFalse(r["rsi_verified"])

    def test_invalid_inputs(self):
        for rows in ([], [{"period": True, "beneficial": True}],
                     [{"period": 1, "beneficial": 1}]):
            with self.assertRaises(ValueError):
                fit(rows)
        with self.assertRaises(ValueError):
            workload(1, 0)
        with self.assertRaises(ValueError):
            workload(1, 1, regime="unknown")
