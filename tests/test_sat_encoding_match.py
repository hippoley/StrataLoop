import unittest
from itertools import permutations
from strataloop.sat_encoding_match import discover_mapping
from strataloop.scoped_sat import transfer_encoding_witness

class SatEncodingMatchTests(unittest.TestCase):
    def test_all_permutations(self):
        a=[[1,-2],[2,3],[-3]]
        for m in permutations(range(1,4)):
            b=[[m[abs(x)-1] if x>0 else -m[abs(x)-1] for x in reversed(c)] for c in reversed(a)]
            r=discover_mapping(3,a,b)
            self.assertEqual(r["status"],"EQUIVALENT_ENCODING")
            self.assertEqual(r["mapping"],list(m))
            self.assertFalse(r["performance_transfer_authorized"])
            self.assertFalse(r["research_deferral_authorized"])
            self.assertIsNotNone(transfer_encoding_witness(3,a,b,r["mapping"],[1,1,0])["witness"])

    def test_ambiguous_is_not_negative_proof(self):
        r=discover_mapping(2,[[1,2]],[[2,1]])
        self.assertEqual((r["status"],r["reason"],r["mapping"]),("NOT_PROVEN","ambiguous",None))

    def test_mismatch(self):
        r=discover_mapping(2,[[1],[-2]],[[1],[2]])
        self.assertEqual(r["status"],"NOT_PROVEN")

    def test_scope_limit(self):
        self.assertEqual(discover_mapping(10001,[],[])["reason"],"scope_limit")
        self.assertEqual(discover_mapping(1,[[1]*129],[[1]*129])["reason"],"scope_limit")

    def test_invalid_inputs(self):
        for a in ([[True]],[[0]],[[3]]):
            with self.assertRaises(ValueError):
                discover_mapping(2,a,[[1]])
        with self.assertRaises(ValueError):
            discover_mapping(2,[],[],rounds=True)
