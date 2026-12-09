import unittest
from strataloop.perception_counterexample import row,search,evolve,identity

class CounterexampleTests(unittest.TestCase):
    def test_active_boundary_probe_refutes_literal_count_rule(self):
        seed=row(3,[[1,-2],[2,3]])
        rule={"expression":("negative_literals",),"threshold":[2,1],"increasing":False}
        r=search(rule,[seed],budget=4)
        self.assertGreater(r["counterexamples"],0)
        self.assertLessEqual(r["oracle_calls"],4)
        self.assertLessEqual(r["proposals"],16)
        self.assertFalse(r["exhaustive"])

    def test_disjoint_audit_and_bounded_evolution(self):
        train=[row(3,[[1,-2],[2,3]]),row(3,[[-1,-2],[2,3]])]
        val=[row(4,[[1,-3],[2,4]]),row(4,[[-1,-3],[2,4]])]
        audit=[row(5,[[1,2],[]]),row(5,[[1,2],[-3,4]])]
        r=evolve(train,val,audit,rounds=2,budget=8)
        self.assertTrue(r["history"])
        self.assertLessEqual(len(r["history"]),2)
        excluded={identity(x["task"]) for x in val+audit}
        for h in r["history"]:
            self.assertLessEqual(h["search"]["oracle_calls"],8)
            self.assertTrue(all(identity(p["observation"]["task"]) not in excluded for p in h["search"]["probes"]))
        self.assertFalse(r["rsi_verified"])
        self.assertFalse(r["execution_authorized"])

    def test_reject_overlap_and_bad_budget(self):
        a=row(2,[[1]])
        with self.assertRaises(ValueError):
            evolve([a],[row(3,[[1]])],[a])
        with self.assertRaises(ValueError):
            search({"constant":True},[a],budget=129)

    def test_zero_budget_no_oracle_calls(self):
        r=search({"constant":True},[row(2,[[1]])],budget=0)
        self.assertEqual(r["oracle_calls"],0)
