import unittest
from strataloop.meta_harness import Policy
from strataloop.meta_reuse import paired, run_arm


class MetaReuseTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.a = Policy(breadth=2)
        self.b = Policy()
        self.data = ([1], [2], [3])

    def evaluator(self, solver, tasks):
        self.calls.append((solver, tuple(tasks)))
        return {"solver":solver,"completed":len(tasks),"elapsed_ns":10}

    def test_shared_cost_is_not_discounted(self):
        unshared = paired(self.a,self.b,[self.data]*2,False,self.evaluator)
        shared = paired(self.a,self.b,[self.data]*2,True,self.evaluator)
        self.assertEqual(shared["pairs"],unshared["pairs"])
        self.assertEqual(shared["passed"],unshared["passed"])
        self.assertEqual(unshared["physical_calls"],14)
        self.assertEqual(shared["physical_calls"],8)
        self.assertEqual(shared["cache_hits"],6)

    def test_cache_expires_after_pair(self):
        first = paired(self.a,self.b,[self.data],True,self.evaluator)
        second = paired(self.a,self.b,[self.data],True,self.evaluator)
        self.assertEqual(first["physical_calls"],second["physical_calls"])
        self.assertEqual(len(self.calls),8)

    def test_phase_isolation_even_with_equal_content(self):
        data = ([1],[1],[1])
        r = paired(self.a,self.b,[data],True,self.evaluator)
        self.assertEqual(r["physical_calls"],4)
        self.assertEqual(self.calls.count(("g3",(1,))),2)

    def test_reject_aliased_phases(self):
        tasks=[1]
        with self.assertRaises(ValueError):
            paired(self.a,self.b,[(tasks,tasks,[2])],True,self.evaluator)

    def test_incomplete_outcomes_reject_promotion(self):
        def incomplete(solver,tasks):
            r=self.evaluator(solver,tasks)
            if tasks==[3]:
                r["completed"]=0
            return r
        self.assertFalse(paired(self.a,self.b,[self.data]*2,True,incomplete)["passed"])

    def test_direct_skips_all_meta_calls(self):
        r=run_arm("direct",[([self.data]*2,[self.data]*2,self.data)],[4],self.evaluator)
        self.assertEqual(r["meta_physical_calls"],0)
        self.assertEqual(r["meta_cache_hits"],0)
        self.assertEqual(len(self.calls),2)

    def test_reject_unknown_cost(self):
        def bad(solver,tasks):
            r=self.evaluator(solver,tasks)
            r["elapsed_ns"]=-1
            return r
        with self.assertRaises(ValueError):
            paired(self.a,self.b,[self.data],True,bad)
