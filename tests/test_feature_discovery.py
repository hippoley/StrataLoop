import unittest
from fractions import Fraction
from strataloop.feature_discovery import features, expressions, induce, classify, experiment
from strataloop.sat_law_induction import workload
from strataloop.sat_probe import digest


class FeatureDiscoveryTests(unittest.TestCase):
    def test_features_ignore_outcomes_and_metadata(self):
        tasks = workload(1, 2)
        before = features(tasks)
        for task in tasks:
            task.update(witness=[0]*6, elapsed_ns=-1, beneficial=False)
        self.assertEqual(features(tasks), before)

    def test_composed_features(self):
        raw = {"change_rate": Fraction(1, 2), "clause_distance": Fraction(1, 3)}
        self.assertEqual(expressions(raw)["joint_drift"], Fraction(1, 6))
        self.assertEqual(expressions(raw)["combined_drift"], Fraction(5, 6))

    def test_induction_uses_only_training_labels(self):
        rows = [{"tasks": workload(1, p), "beneficial": p >= 2} for p in (1,2,3,6)]
        r = induce(rows)
        self.assertEqual(r["errors"], 0)
        self.assertTrue(all(classify(r["rule"], x["tasks"]) == x["beneficial"] for x in rows))

    def test_frozen_extrapolation(self):
        r = experiment()
        self.assertEqual(len(r["training"]), 32)
        self.assertEqual(len(r["audit"]), 16)
        self.assertEqual(r["fit"], induce(r["training"]))
        self.assertEqual(r["frozen_sha256"], digest(r["fit"]["rule"]))
        self.assertFalse({x["cohort_sha256"] for x in r["training"]} &
                         {x["cohort_sha256"] for x in r["audit"]})
        self.assertEqual(r["feature_errors"], len(r["counterexamples"]))
        self.assertFalse(r["rsi_verified"])

    def test_extract_once_per_training_cohort(self):
        from unittest.mock import patch
        rows=[{"tasks":workload(1,p),"beneficial":p>=2} for p in (1,2,3,6)]
        with patch("strataloop.feature_discovery.features",wraps=features) as extract:
            result=induce(rows)
            self.assertEqual(extract.call_count,len(rows))
        self.assertEqual(result["errors"],sum(
            classify(result["rule"],row["tasks"])!=row["beneficial"] for row in rows))
