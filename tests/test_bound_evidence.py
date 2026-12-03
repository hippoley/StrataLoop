import hashlib
import json
import unittest
from strataloop.bound_evidence import verify, MAX_BYTES


def encode(x):
    return json.dumps(x,sort_keys=True).encode()


class BoundEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.base=dict(cohort="c",evaluator="e",revision="a",predictions="p1",count=10,
                       metrics=dict(cost=10,correctness=1))
        self.candidate={**self.base,"revision":"b","predictions":"p2",
                        "metrics":dict(cost=8,correctness=1)}
        self.policy=dict(schema="strataloop.policy.v0.2",cohort="c",evaluator="e",count=10,
                         baseline_sha256=hashlib.sha256(encode(self.base)).hexdigest(),
                         targets=[dict(metric="cost",direction="lower_is_better",threshold=1)],
                         guards=[dict(metric="correctness",direction="higher_is_better",threshold=0)])

    def check(self):
        return verify(encode(self.policy),encode(self.base),encode(self.candidate))

    def test_accept_bound_baseline(self):
        self.assertEqual(self.check()["decision"],"accept")

    def test_inflated_baseline(self):
        self.base["metrics"]["cost"]=100
        self.assertEqual(self.check()["decision"],"incomparable")

    def test_candidate_regression(self):
        self.candidate["metrics"]["correctness"]=0
        self.assertEqual(self.check()["decision"],"reject")

    def test_candidate_cannot_replace_policy(self):
        self.candidate["baseline_sha256"]="0"*64
        self.assertEqual(self.check()["decision"],"invalid")

    def test_unknown_or_oversized_document(self):
        self.policy["schema"]="unknown"
        self.assertEqual(self.check()["decision"],"invalid")
        self.assertEqual(verify(b"x"*(MAX_BYTES+1),b"",b"")["decision"],"invalid")
