import unittest
from itertools import product,permutations
from strataloop.scoped_sat import encoding_equivalence,transfer_encoding_witness,satisfies

class EncodingEquivalenceTests(unittest.TestCase):
    def test_relabel_and_reorder(self):
        a=[[1,-2],[2,3],[-3]]
        b=[[-1],[1,3],[-3,2]]
        e=encoding_equivalence(3,a,b,[2,3,1])
        self.assertEqual(e["status"],"EQUIVALENT_ENCODING")
        self.assertNotEqual(e["source_sha256"],e["target_sha256"])
        for k in ("performance_transfer_authorized","research_deferral_authorized","execution_authorized","rsi_verified"):
            self.assertIs(e[k],False)
        self.assertEqual(transfer_encoding_witness(3,a,b,[2,3,1],[1,1,0])["witness"],[0,1,1])

    def test_non_equivalent_not_proven(self):
        self.assertEqual(encoding_equivalence(2,[[1]],[[2]],[1,2])["status"],"NOT_PROVEN")

    def test_duplicate_clause_not_silently_ignored(self):
        self.assertEqual(encoding_equivalence(2,[[1],[1]],[[1]],[1,2])["status"],"NOT_PROVEN")

    def test_invalid_mapping(self):
        for m in ([1,1],[True,2],[1],[1,3]):
            with self.subTest(mapping=m),self.assertRaises(ValueError):
                encoding_equivalence(2,[[1]],[[1]],m)

    def test_invalid_witness(self):
        with self.assertRaises(ValueError):
            transfer_encoding_witness(2,[[1]],[[2]],[2,1],[0,0])

    def test_exhaustive_small_truth_table(self):
        a=[[1,-2],[2,3],[-3]]
        for m in permutations(range(1,4)):
            b=[[m[abs(x)-1] if x>0 else -m[abs(x)-1] for x in reversed(c)] for c in reversed(a)]
            self.assertEqual(encoding_equivalence(3,a,b,list(m))["status"],"EQUIVALENT_ENCODING")
            for vals in product((0,1),repeat=3):
                mapped=[0]*3
                for i,v in enumerate(m):
                    mapped[v-1]=vals[i]
                self.assertEqual(satisfies(a,vals),satisfies(b,mapped))
                if satisfies(a,vals):
                    self.assertEqual(transfer_encoding_witness(3,a,b,list(m),list(vals))["witness"],mapped)
