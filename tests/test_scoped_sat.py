import unittest
from strataloop.scoped_sat import digest, verify


class ScopedReceiptTests(unittest.TestCase):
    def setUp(self):
        self.base = [[1, 2], [-1, 2]]
        self.receipt = {"schema": "strataloop.scoped-sat.v0.1",
                        "base_sha256": digest({"n": 2, "base": self.base}),
                        "assignment": [1, 1]}

    def decide(self, assumptions, revoked=None, base=None):
        return verify(self.receipt, n=2, base=self.base if base is None else base,
                      assumptions=assumptions, revoked=set() if revoked is None else revoked)["decision"]

    def test_compatible_changes(self):
        self.assertEqual(self.decide([1]), "valid_witness")
        self.assertEqual(self.decide([2]), "valid_witness")

    def test_conflict(self):
        self.assertEqual(self.decide([-1]), "incompatible")

    def test_scope_change(self):
        self.assertEqual(self.decide([1], base=[[1]]), "scope_mismatch")

    def test_revocation(self):
        self.assertEqual(self.decide([1], {digest(self.receipt)}), "revoked")

    def test_forged_witness(self):
        self.receipt["assignment"] = [1, 0]
        self.assertEqual(self.decide([1]), "invalid_witness")

    def test_invalid_types_and_literals(self):
        self.assertEqual(self.decide([0]), "invalid")
        self.assertEqual(self.decide([3]), "invalid")
        self.receipt["assignment"] = [True, 1]
        self.assertEqual(self.decide([1]), "invalid")
