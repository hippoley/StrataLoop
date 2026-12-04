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
