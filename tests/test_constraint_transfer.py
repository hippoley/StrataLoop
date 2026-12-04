import unittest
from strataloop.constraint_transfer import rup

class ConstraintTransferTests(unittest.TestCase):
    def test_unit_chain(self):
        self.assertEqual(rup(3,[[1],[-1,2],[-2,3]],[3])["status"],"VERIFIED")

    def test_scope_change(self):
        self.assertEqual(rup(3,[[1],[-1,2],[-2,3]],[3])["status"],"VERIFIED")
        self.assertEqual(rup(3,[[-1,2],[-2,3]],[3])["status"],"NOT_PROVEN")

    def test_budget(self):
        self.assertEqual(rup(3,[[1],[-1,2],[-2,3]],[3],1)["status"],"UNRESOLVED")

    def test_duplicate_literal_and_tautology(self):
        self.assertEqual(rup(2,[[1,1],[-1,2]],[2])["status"],"VERIFIED")
        self.assertEqual(rup(2,[],[1,-1])["status"],"VERIFIED")

    def test_non_rup_entailment(self):
        self.assertEqual(rup(3,[[1,2],[1,-2],[-1,3]],[3])["status"],"VERIFIED")
        self.assertEqual(rup(3,[[1,2],[1,-2],[-1,3]],[-3])["status"],"NOT_PROVEN")

    def test_invalid_literal(self):
        with self.assertRaises(ValueError):
            rup(2,[[1]],[3])
