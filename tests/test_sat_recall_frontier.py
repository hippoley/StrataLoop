import unittest
from strataloop.sat_recall_frontier import fixture,cohort,experiment
from strataloop.sat_fingerprint_ablation import key,run,run_lazy

class RecallTests(unittest.TestCase):
    def test_collision_and_distinction(self):
        a,b=fixture()
        self.assertEqual(key(a,False),key(b,False))
        self.assertNotEqual(key(a,True),key(b,True))
    def test_recover_ninth_candidate(self):
        a,q=cohort(9,89101)
        self.assertEqual(run(a,q,False)["hits"],0)
        self.assertEqual(run_lazy(a,q)["hits"],4)
    def test_full_frontier(self):
        r=experiment()
        self.assertEqual(len(r["rows"]),12)
        self.assertEqual(r["hits"],{"base":12,"enhanced":48,"lazy":48})
        self.assertFalse(r["deployment_authorized"])
