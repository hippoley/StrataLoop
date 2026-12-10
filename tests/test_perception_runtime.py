import unittest
import hashlib
from strataloop.perception_runtime import PerceptionRuntime
from strataloop.perception_counterexample import row

def raw(n,clauses):
    b=("p cnf %d %d\n"%(n,len(clauses))+"".join(" ".join(map(str,c))+" 0\n" for c in clauses)).encode()
    return b,hashlib.sha256(b).hexdigest()

class RuntimeTests(unittest.TestCase):
    def test_runtime_conflict_triggers_research(self):
        def solver(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[0,1]}
        k=PerceptionRuntime(solver)
        from unittest.mock import patch
        with patch("strataloop.multiround_kernel.perf_counter_ns",side_effect=range(0,1000000,1000)):
            a=k.run(*raw(2,[[1,2]]),budget=4)
            b=k.run(*raw(2,[[-1, -2]]),budget=4)
        self.assertFalse(a["research_needed"])
        self.assertTrue(b["research_needed"])
        self.assertEqual(len(k.rows),2)

    def test_rule_only_skips_probe(self):
        k=PerceptionRuntime()
        k.rule={"constant":False}
        result=k.run(*raw(2,[[-1]]),budget=3)
        self.assertEqual(result["status"],"SAT_VERIFIED")
        self.assertNotIn("constant_one",[e["action"] for e in result["events"]])

    def test_research_rejects_overlap_and_reports_cost(self):
        from unittest.mock import patch
        def solver(task,conflicts,solver_name):
            return {"status":"UNRESOLVED","witness":None}
        k=PerceptionRuntime(solver)
        k.rows=[row(2,[[1,2]]),row(2,[[-1,-2]])]
        val=[row(3,[[1,3]]),row(3,[[-1,-3]])]
        audit=[row(4,[[1,4]]),row(4,[[-1,-4]])]
        with self.assertRaises(ValueError):
            k.investigate(val,audit,[raw(2,[[1,2]])])
        result=k.investigate(val,audit,[raw(5,[[1,5]]),raw(5,[[-1,-5]])])
        self.assertIn("research_ns",result)
        self.assertFalse(result["rsi_verified"])
        self.assertEqual(k.research_attempts,1)
