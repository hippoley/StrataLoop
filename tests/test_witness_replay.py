import unittest
from strataloop.clause_replay_economics import replay_witness

class WitnessReplayTests(unittest.TestCase):
    def test_witness_only_reuses_source_assignment(self):
        task={"n":2,"clauses":[[1,2]],"sha256":"fixture"}
        target={"n":2,"clauses":[[1,2],[1]],"sha256":"fixture"}
        result=replay_witness(task,target,[1,0])
        self.assertEqual(result["status"],"SAT_VERIFIED")
        self.assertEqual(result["stats"],{"conflicts":0,"decisions":0,"propagations":0,"restarts":0})

    def test_witness_rejected_if_target_changes(self):
        task={"n":2,"clauses":[[1]],"sha256":"fixture"}
        target={"n":2,"clauses":[[1],[-1]],"sha256":"fixture"}
        result=replay_witness(task,target,[1,0])
        self.assertEqual(result["status"],"WITNESS_REJECTED")

    def test_invalid_source_witness_never_reused(self):
        task={"n":2,"clauses":[[1]],"sha256":"fixture"}
        target={"n":2,"clauses":[[1]],"sha256":"fixture"}
        result=replay_witness(task,target,[0,0])
        self.assertEqual(result["status"],"SOURCE_WITNESS_INVALID")
