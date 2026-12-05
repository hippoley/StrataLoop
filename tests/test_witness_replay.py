import unittest
from strataloop.clause_replay_economics import replay_witness, target_formula, arm_order, witness_or_solve, MODES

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

    def test_four_arm_rotation(self):
        for position in range(4):
            self.assertEqual({arm_order(i)[position] for i in range(4)},set(MODES))

    def test_target_identity(self):
        task={"n":2,"clauses":[[1,2]],"sha256":"fixture"}
        a=target_formula(task,1)
        b=target_formula(task,-1)
        self.assertNotEqual(a["sha256"],b["sha256"])
        self.assertEqual(a["source_sha256"],task["sha256"])
        self.assertEqual(task["clauses"],[[1,2]])

    def test_hit_never_calls_fallback(self):
        task={"n":2,"clauses":[[1,2]],"sha256":"fixture"}
        def unexpected(_):
            self.fail("solver called on hit")
        result=witness_or_solve(task,target_formula(task,1),[1,0],unexpected)
        self.assertEqual(result["reuse_status"],"HIT")

    def test_miss_falls_back_on_satisfiable_target(self):
        task={"n":2,"clauses":[[1,2]],"sha256":"fixture"}
        target=target_formula(task,-1)
        calls=[]
        def fallback(formula):
            calls.append(formula)
            return {"status":"SAT_VERIFIED","witness":[0,1],"stats":{}}
        result=witness_or_solve(task,target,[1,0],fallback)
        self.assertEqual(calls,[target])
        self.assertEqual(result["reuse_status"],"WITNESS_REJECTED")
        self.assertEqual(result["witness"],[0,1])

    def test_forged_fallback_rejected(self):
        task={"n":2,"clauses":[[1,2]],"sha256":"fixture"}
        with self.assertRaises(ValueError):
            witness_or_solve(task,target_formula(task,-1),[1,0],
                             lambda _: {"status":"SAT_VERIFIED","witness":[1,0]})
