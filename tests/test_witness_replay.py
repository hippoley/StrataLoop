import unittest
from strataloop.clause_replay_economics import run

class WitnessReplayTests(unittest.TestCase):
    def test_witness_only_reuses_source_assignment(self):
        task={"n":2,"clauses":[[1,2]],"sha256":"fixture"}
        result=run(task,"witness",restriction=1)
        self.assertEqual(result["source"]["status"],"SAT_VERIFIED")
        self.assertEqual(result["target"]["status"],"SAT_VERIFIED")
        self.assertEqual(result["target"]["stats"],{"conflicts":0,"decisions":0,"propagations":0,"restarts":0})

    def test_witness_rejected_if_target_changes(self):
        task={"n":2,"clauses":[[1]],"sha256":"fixture"}
        result=run(task,"witness",restriction=-1)
        self.assertEqual(result["target"]["status"],"WITNESS_REJECTED")
