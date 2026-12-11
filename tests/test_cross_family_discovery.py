import unittest
from fractions import Fraction
from strataloop.cross_family_discovery import graph_features, fit_graph, predict

class CrossFamilyTests(unittest.TestCase):
    def test_graph_features(self):
        tasks = [{"edges": [[0,1],[1,2]]},{"edges": [[0,1],[0,2]]}]
        f = graph_features(tasks)
        self.assertEqual(f["change_rate"], Fraction(1))
        self.assertEqual(f["clause_distance"], Fraction(2,3))
        self.assertEqual(f["joint_drift"], Fraction(2,3))

    def test_inherited_search_is_subset(self):
        stable = [{"edges": [[0,1]]},{"edges": [[0,1]]}]
        drift = [{"edges": [[0,1]]},{"edges": [[1,2]]}]
        rows = [{"tasks":stable,"beneficial":True},{"tasks":drift,"beneficial":False}]
        fresh = fit_graph(rows, ("change_rate","clause_distance","joint_drift","combined_drift"))
        inherited = fit_graph(rows, ("clause_distance",))
        self.assertLess(inherited["candidate_count"], fresh["candidate_count"])
        self.assertEqual(inherited["errors"], 0)
        self.assertTrue(predict(inherited["rule"],stable))
        self.assertFalse(predict(inherited["rule"],drift))

    def test_empty_calibration(self):
        with self.assertRaises(ValueError):
            fit_graph([], ("change_rate",))

    def test_feature_extraction_once_per_cohort(self):
        from unittest.mock import patch
        rows = [{"tasks":[{"edges":[[0,1]]},{"edges":edges}],
                 "beneficial":beneficial}
                for edges,beneficial in (([[0,1]],True),([[1,2]],False),
                                         ([[0,1],[1,2]],True))]
        with patch("strataloop.cross_family_discovery.graph_features",
                   wraps=graph_features) as extract:
            result = fit_graph(rows, ("change_rate","clause_distance","joint_drift","combined_drift"))
            self.assertEqual(extract.call_count,len(rows))
        self.assertEqual(result["errors"],sum(
            predict(result["rule"],r["tasks"]) != r["beneficial"] for r in rows))


class EconomicAssessmentTests(unittest.TestCase):
    def fixture(self):
        rule={"feature":"clause_distance","threshold":[1,2],"increasing":False}
        arms={
            "fresh":{"fit":{"rule":rule,"candidate_count":20},"audit_errors":0,
                     "cold_estimated_ns":1000,"warm_estimated_ns":1000},
            "inherited":{"fit":{"rule":dict(rule),"candidate_count":4},"audit_errors":0,
                         "cold_estimated_ns":700,"warm_estimated_ns":600}}
        return rule,arms,{"always_incremental":900,"always_witness":800}

    def test_positive_is_estimate_only(self):
        from strataloop.cross_family_discovery import assessment
        r=assessment(*self.fixture())
        self.assertEqual(r["status"],"ESTIMATED_GAIN_CANDIDATE")
        self.assertFalse(r["execution_authorized"])
        self.assertFalse(r["rsi_verified"])

    def test_constant_is_not_transfer(self):
        from strataloop.cross_family_discovery import assessment
        rule,arms,fixed=self.fixture()
        arms["inherited"]["fit"]["rule"]={"constant":True}
        self.assertIn("nonconstant_transfer",assessment(rule,arms,fixed)["failed"])
        self.assertIn("nonconstant_transfer",assessment({"constant":True},arms,fixed)["failed"])

    def test_cheaper_search_can_still_lose_to_fixed(self):
        from strataloop.cross_family_discovery import assessment
        rule,arms,fixed=self.fixture()
        fixed["always_witness"]=500
        r=assessment(rule,arms,fixed)
        self.assertEqual(r["status"],"NO_VERIFIED_IMPROVEMENT")
        self.assertIn("cold_beats_fixed",r["failed"])
        self.assertIn("warm_beats_fixed",r["failed"])

    def test_audit_regression_blocks_gain(self):
        from strataloop.cross_family_discovery import assessment
        rule,arms,fixed=self.fixture()
        arms["inherited"]["audit_errors"]=1
        self.assertIn("no_audit_regression",assessment(rule,arms,fixed)["failed"])

    def test_invalid_cost_rejected(self):
        from strataloop.cross_family_discovery import assessment
        for v in (0,-1,True,float("nan"),float("inf")):
            rule,arms,fixed=self.fixture()
            arms["inherited"]["cold_estimated_ns"]=v
            with self.assertRaises(ValueError):
                assessment(rule,arms,fixed)
