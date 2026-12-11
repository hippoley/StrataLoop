import hashlib
import unittest
from strataloop.perception_frontier import observe,refine

def row(n,clauses):
    raw=("p cnf %d %d\n"%(n,len(clauses))+"".join(" ".join(map(str,c))+" 0\n" for c in clauses)).encode()
    return observe(raw,hashlib.sha256(raw).hexdigest())

class PerceptionFrontierTests(unittest.TestCase):
    def test_detect_aliasing_and_refine_on_disjoint_audit(self):
        train=[row(3,[[1,-2],[2,3]]),row(3,[[-1,-2],[2,3]]),
               row(3,[[2,-3],[1,3]]),row(3,[[-2,-3],[1,3]])]
        audit=[row(4,[[1,-3],[2,4]]),row(4,[[-1,-3],[2,4]])]
        r=refine(train,audit)
        self.assertEqual(r["initial_ambiguity"],2)
        self.assertEqual(r["candidate_audit_errors"],0)
        self.assertEqual(r["baseline_audit_errors"],1)
        self.assertGreater(r["candidate_count"],0)
        self.assertFalse(r["economic_benefit_verified"])
        self.assertFalse(r["rsi_verified"])

    def test_no_ambiguity_no_search(self):
        r=refine([row(2,[[1]])],[row(3,[[2]])])
        self.assertEqual(r["candidate_count"],0)

    def test_reject_overlap_and_false_label(self):
        a=row(2,[[1],[-2]])
        with self.assertRaises(ValueError):
            refine([a],[row(2,[[-2],[1]])])
        a["label"]=True
        with self.assertRaises(ValueError):
            refine([a],[row(3,[[1]])])

    def test_candidate_budget(self):
        r=refine([row(2,[[1]]),row(2,[[-1]])],[row(3,[[2]]),row(3,[[-2]])],max_candidates=1)
        self.assertLessEqual(r["candidate_count"],1)
