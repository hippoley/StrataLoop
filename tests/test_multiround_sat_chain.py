import unittest
from strataloop.multiround_sat_chain import run_multiround_sat_chain

TASK_A = "p cnf 2 2\n1 0\n-2 0\n"
TASK_B = "c reordered clauses, same satisfying assignment\np cnf 2 2\n-2 0\n1 0\n"

class MultiRoundSatChainTests(unittest.TestCase):
    def test_three_stage_chain_transfers_and_independently_audits_witness(self):
        calls=[]
        def native(task,conflicts,solver_name):
            calls.append(solver_name)
            return {"status":"SAT_VERIFIED","witness":[1,0]}
        result=run_multiround_sat_chain(chain_id="sat-transfer-test",
            task_a=TASK_A,task_b=TASK_B,budget_per_task=4,solver=native)
        self.assertTrue(result["complete"])
        self.assertEqual(len(result["stage_receipts"]),3)
        self.assertEqual(result["stage_receipts"][-1].frontier_score,1.0)
        self.assertEqual(calls,["g3"])
        self.assertFalse(result["rsi_verified"])

    def test_identical_task_bytes_are_not_a_transfer_experiment(self):
        with self.assertRaisesRegex(ValueError,"different source digests"):
            run_multiround_sat_chain(chain_id="same-task",task_a=TASK_A,
                task_b=TASK_A,solver=lambda **kwargs:self.fail("must reject"))

    def test_unsolved_source_stops_before_transfer(self):
        def unresolved(task,conflicts,solver_name):
            return {"status":"UNRESOLVED","witness":None}
        result=run_multiround_sat_chain(chain_id="unresolved-source",
            task_a=TASK_A,task_b=TASK_B,budget_per_task=3,solver=unresolved)
        self.assertFalse(result["complete"])
        self.assertEqual(len(result["stage_receipts"]),1)
        self.assertEqual(result["stage_receipts"][0].status.value,"invalid_deliverable")

if __name__ == "__main__":
    unittest.main()
