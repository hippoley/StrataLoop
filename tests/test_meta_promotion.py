import unittest
from strataloop.meta_harness import Policy
from strataloop.meta_promotion import compare, run_arm


class MetaPromotionTests(unittest.TestCase):
    def setUp(self):
        self.tick = 0
        self.data = ([1], [2], [3])
        self.stages = [([self.data]*2, [self.data]*2, self.data)]*2

    def clock(self):
        return self.tick

    def evaluate(self, solver, tasks):
        self.tick += 10
        return {"solver": solver, "completed": len(tasks), "elapsed_ns": 10}

    def test_two_pairs_required(self):
        r = compare(Policy(breadth=2), Policy(), [self.data],
                    self.evaluate, self.clock)
        self.assertFalse(r["passed"])

    def test_narrower_generator_can_pass(self):
        r = compare(Policy(breadth=2), Policy(), [self.data]*2,
                    self.evaluate, self.clock)
        self.assertTrue(r["passed"])
        self.assertEqual(len(r["pairs"]), 2)

    def test_ties_and_more_expensive_rejected(self):
        for candidate in (Policy(direction=-1), Policy(breadth=2)):
            self.assertFalse(compare(Policy(), candidate, [self.data]*2,
                                     self.evaluate, self.clock)["passed"])

    def test_failed_outcome_rejected(self):
        def incomplete(solver, tasks):
            r = self.evaluate(solver,tasks)
            if tasks == [3]:
                r["completed"] = 0
            return r
        self.assertFalse(compare(Policy(breadth=2), Policy(), [self.data]*2,
                                 incomplete,self.clock)["passed"])

    def test_frozen_and_rejected_meta_never_change_generator(self):
        for mode in ("meta_frozen","meta_promoted"):
            r = run_arm(mode,self.stages,[4],self.evaluate,self.clock)
            self.assertEqual(r["final_policy"], {"solver":"g3","breadth":1,"direction":1})
            self.assertTrue(all(not g["meta_promoted"] for g in r["ledger"]))
            self.assertTrue(all(g["validation"] is None for g in r["ledger"]))

    def test_direct_avoids_meta_and_task_search(self):
        r = run_arm("direct",self.stages,[4],self.evaluate,self.clock)
        self.assertEqual(r["total_ns"],30)
        self.assertEqual(r["completed"],2)
        self.assertTrue(all(g["selection"] is None for g in r["ledger"]))


    def test_promotion_requires_separate_validation(self):
        # Generation zero: wider exploration costs more and is rejected.
        # Generation one: reverse direction finds g4; its inner learning
        # episode has lower cost than the forward direction on both splits.
        def evaluator(solver, tasks):
            ns = 1 if solver == "g4" else 100
            self.tick += ns
            return {"solver": solver, "completed": len(tasks), "elapsed_ns": ns}

        stages = [([self.data]*2, [self.data]*2, self.data)]*2
        result = run_arm("meta_promoted", stages, [4], evaluator, self.clock)
        self.assertFalse(result["ledger"][0]["meta_promoted"])
        self.assertTrue(result["ledger"][1]["selection"]["passed"])
        self.assertTrue(result["ledger"][1]["validation"]["passed"])
        self.assertTrue(result["ledger"][1]["meta_promoted"])
        self.assertEqual(result["final_policy"]["direction"], -1)
        frozen = run_arm("meta_frozen", stages, [4], evaluator, self.clock)
        self.assertEqual(frozen["final_policy"]["direction"], 1)

    def test_meta_validation_failure_retains_incumbent(self):
        validation_data = ([11], [12], [13])

        def evaluator(solver, tasks):
            ns = 1 if solver == "g4" and tasks[0] < 10 else 100
            self.tick += ns
            return {"solver": solver, "completed": len(tasks), "elapsed_ns": ns}

        stages = [([self.data]*2, [validation_data]*2, self.data)]*2
        result = run_arm("meta_promoted", stages, [4], evaluator, self.clock)
        self.assertTrue(result["ledger"][1]["selection"]["passed"])
        self.assertFalse(result["ledger"][1]["validation"]["passed"])
        self.assertFalse(result["ledger"][1]["meta_promoted"])
        self.assertEqual(result["final_policy"]["direction"], 1)
