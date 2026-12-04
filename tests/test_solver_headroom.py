import unittest
from strataloop.solver_headroom import headroom

def report(key,costs,comparable=True):
    return {"schema":"strataloop.external-baseline.v1","sha256":key,
            "median_ns":dict(zip(("g3","m22","g4"),costs)),
            "comparable_verified_sat":comparable}

class HeadroomTests(unittest.TestCase):
    def test_single_instance_has_no_fixed_baseline_headroom(self):
        r=headroom([report("a",(10,20,30))])
        self.assertEqual(r["optimistic_headroom_ns"],0)

    def test_complementary_solvers(self):
        r=headroom([report("a",(10,100,100)),report("b",(100,10,100))])
        self.assertEqual(r["best_fixed_ns"],110)
        self.assertEqual(r["oracle_ns"],20)
        self.assertEqual(r["optimistic_headroom_ns"],90)
        self.assertFalse(r["rsi_verified"])

    def test_exclusions_visible(self):
        r=headroom([report("a",(10,20,30)),report("b",(1,1,1),False)])
        self.assertEqual(r["excluded"],["b"])
        self.assertEqual(r["status"],"DESCRIPTIVE_SUBSET")

    def test_invalid_and_duplicate(self):
        for v in (0,-1,True,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                headroom([report("a",(v,20,30))])
        with self.assertRaises(ValueError):
            headroom([report("a",(10,20,30))]*2)

    def test_no_comparable_inputs(self):
        self.assertEqual(headroom([report("a",(1,1,1),False)])["status"],"UNRESOLVED")
