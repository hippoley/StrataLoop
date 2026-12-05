import unittest
from strataloop.meta_harness import Policy, run_arm


class MetaHarnessTests(unittest.TestCase):
    def test_policy_changes_candidate_generator(self):
        self.assertEqual([p.solver for p in Policy().proposals()[:1]], ["m22"])
        self.assertEqual([p.solver for p in Policy(breadth=2,direction=-1).proposals()[:2]], ["g4","mgh"])
        with self.assertRaises(ValueError):
            Policy(breadth=0)

    def test_meta_changes_generator_but_frozen_does_not(self):
        def tied(solver,tasks):
            return {"solver":solver,"completed":len(tasks),"elapsed_ns":100}
        stages=[([1],[2],[3])]*3
        meta=run_arm("meta",stages,[4],tied)
        frozen=run_arm("frozen",stages,[4],tied)
        self.assertEqual(meta["ledger"][0]["next"]["breadth"],2)
        self.assertEqual(meta["ledger"][0]["next"],meta["ledger"][1]["prior"])
        self.assertEqual(len(meta["ledger"][1]["screened"]),2)
        self.assertEqual(frozen["final_policy"],{"solver":"g3","breadth":1,"direction":1})

    def test_validation_rejects_screening_only_gain(self):
        def evaluator(solver,tasks):
            return {"solver":solver,"completed":len(tasks),
                    "elapsed_ns":1 if solver=="m22" and tasks==[1] else 10}
        r=run_arm("task_only",[([1],[2],[3])],[4],evaluator)
        self.assertEqual(r["final_policy"]["solver"],"g3")
        self.assertEqual(len(r["ledger"][0]["validation"]),2)

    def test_deployment_and_audit_do_not_change_policy(self):
        def evaluator(solver,tasks):
            return {"solver":solver,"completed":0 if tasks in ([3],[4]) else len(tasks),
                    "elapsed_ns":1 if solver=="m22" else 10}
        r=run_arm("meta",[([1],[2],[3])],[4],evaluator)
        self.assertEqual(r["final_policy"]["solver"],"m22")
        self.assertEqual(r["completed"],0)
        self.assertEqual(r["audit"]["completed"],0)

    def test_direct_has_no_candidate_evaluation(self):
        def evaluator(solver,tasks):
            return {"solver":solver,"completed":len(tasks),"elapsed_ns":1}
        r=run_arm("direct",[([1],[2],[3])],[4],evaluator)
        self.assertEqual(r["ledger"][0]["screened"],[])
        self.assertIsNone(r["ledger"][0]["screening_baseline"])
