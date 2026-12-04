import hashlib
import unittest
from strataloop.receipt_discrimination import check_receipt, discriminate


class ReceiptDiscriminationTests(unittest.TestCase):
    def fixture(self,raw=b"p cnf 2 2\n1 0\n-2 0\n",witness=None):
        digest=hashlib.sha256(raw).hexdigest()
        return raw,digest,{"sha256":digest,"status":"SAT_VERIFIED",
                           "witness":[1,0] if witness is None else witness,
                           "rsi_verified":False}

    def test_all_seven_response_mutations_detected(self):
        r=discriminate(*self.fixture())
        self.assertEqual(r["detected"],7)
        self.assertEqual(r["total"],7)
        self.assertEqual(r["not_exercised"],[])
        self.assertFalse(r["timing_authenticated"])
        self.assertFalse(r["rsi_verified"])

    def test_weak_checker_exposes_survivors(self):
        r=discriminate(*self.fixture(),checker=lambda raw,digest,receipt:True)
        self.assertEqual(r["detected"],0)
        self.assertEqual(r["total"],7)

    def test_positive_control_must_pass(self):
        with self.assertRaises(ValueError):
            discriminate(*self.fixture(),checker=lambda *args:False)

    def test_tautology_not_counted_as_invalid_model(self):
        r=discriminate(*self.fixture(b"p cnf 2 1\n1 -1 0\n"))
        self.assertEqual(r["total"],6)
        self.assertEqual(r["not_exercised"],["falsified_clause"])

    def test_multiple_valid_assignments_accepted(self):
        raw,digest,receipt=self.fixture(b"p cnf 2 1\n1 2 0\n",[1,0])
        self.assertTrue(check_receipt(raw,digest,receipt))
        receipt["witness"]=[0,1]
        self.assertTrue(check_receipt(raw,digest,receipt))

    def test_input_digest_is_trust_anchor(self):
        raw,digest,receipt=self.fixture()
        with self.assertRaises(ValueError):
            check_receipt(raw+b"c altered\n",digest,receipt)
