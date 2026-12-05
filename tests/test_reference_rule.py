import unittest
from itertools import product
from strataloop.reference_rule import vector, decide, reference_fit
from strataloop.cross_family_discovery import graph_features, predict, fit_graph

NAMES=("change_rate","clause_distance","joint_drift","combined_drift")


class ReferenceRuleTests(unittest.TestCase):
    def test_exhaustive_small_stream_features(self):
        edges=[[],[[0,1]],[[1,2]],[[0,1],[1,2]]]
        for sequence in product(edges,repeat=3):
            tasks=[{"edges":e} for e in sequence]
            self.assertEqual(vector(tasks),graph_features(tasks))

    def test_fit_and_prediction_parity(self):
        cohorts=[
            [{"edges":[]},{"edges":[]}],
            [{"edges":[[0,1]]},{"edges":[[0,1],[1,2]]}],
            [{"edges":[[0,1]]},{"edges":[[1,2]]}],
            [{"edges":[[0,1]]},{"edges":[[0,1]]},{"edges":[[1,2]]}],
        ]
        for labels in product((False,True),repeat=len(cohorts)):
            rows=[{"tasks":t,"beneficial":b} for t,b in zip(cohorts,labels)]
            for names in (NAMES,(),("clause_distance",)):
                result=reference_fit(rows,names)
                self.assertEqual(result,fit_graph(rows,names))
                for tasks in cohorts:
                    self.assertEqual(decide(result["rule"],tasks),predict(result["rule"],tasks))

    def test_threshold_equality(self):
        tasks=[{"edges":[[0,1]]},{"edges":[[1,2]]}]
        rule={"feature":"clause_distance","threshold":[1,1],"increasing":True}
        self.assertTrue(decide(rule,tasks))
        rule["increasing"]=False
        self.assertFalse(decide(rule,tasks))

    def test_empty_calibration(self):
        with self.assertRaises(ValueError):
            reference_fit([],NAMES)
