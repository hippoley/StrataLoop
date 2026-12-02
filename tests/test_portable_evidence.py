import unittest
import tempfile
from pathlib import Path
from copy import deepcopy
from strataloop.portable_evidence import assess, load_document


class PortableEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.policy = dict(schema="strataloop.policy.v0.1", cohort="c", evaluator="e", count=10,
                           targets=[dict(metric="cost", direction="lower_is_better", threshold=1)],
                           guards=[dict(metric="correctness", direction="higher_is_better", threshold=0)])
        base = dict(cohort="c", evaluator="e", revision="a", predictions="p1", count=10,
                    metrics=dict(cost=10, correctness=1))
        candidate = deepcopy(base)
        candidate.update(revision="b", predictions="p2")
        candidate["metrics"]["cost"] = 8
        self.evidence = dict(schema="strataloop.evidence.v0.1", baseline=base, candidate=candidate)

    def test_valid_report(self):
        self.assertEqual(assess(self.policy, self.evidence)["decision"], "accept")

    def test_guard_regression(self):
        self.evidence["candidate"]["metrics"]["correctness"] = 0
        self.assertEqual(assess(self.policy, self.evidence)["decision"], "reject")

    def test_both_snapshots_replaced(self):
        for key in ("baseline", "candidate"):
            self.evidence[key]["cohort"] = "attacker"
        self.assertEqual(assess(self.policy, self.evidence)["decision"], "incomparable")

    def test_candidate_cannot_supply_policy(self):
        self.evidence["targets"] = []
        with self.assertRaises(ValueError):
            assess(self.policy, self.evidence)

    def test_no_zero_gain_policy(self):
        self.policy["targets"][0]["threshold"] = 0
        with self.assertRaises(ValueError):
            assess(self.policy, self.evidence)

    def test_duplicate_and_nonfinite_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "input.json"
            for raw in ('{"a":1,"a":2}', '{"a":NaN}'):
                p.write_text(raw)
                with self.assertRaises(ValueError):
                    load_document(p)
