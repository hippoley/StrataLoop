import json
import unittest
from pathlib import Path

from strataloop.evidence import (
    MetricDirection,
    MetricGate,
    ProbeSnapshot,
    PromotionDecision,
    PromotionGate,
    RealityDeltaReceipt,
)


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "reality-probe-002.json"


def snapshot(probe_id, cohort, evaluator, row):
    return ProbeSnapshot(
        probe_id=probe_id,
        data_sha256=cohort["data_sha256"],
        predictions_sha256=row["predictions_sha256"],
        source_revision=row["source_revision"],
        evaluator_revision=evaluator["revision_sha"],
        sample_count=cohort["sample_count"],
        metrics=row["metrics"],
        artifact_digest=row["artifact_digest"],
    )


def gate_from_json(policy):
    direction = {
        "higher_is_better": MetricDirection.HIGHER_IS_BETTER,
        "lower_is_better": MetricDirection.LOWER_IS_BETTER,
    }
    targets = tuple(
        MetricGate(
            item["metric"],
            direction[item["direction"]],
            min_improvement=float(item.get("min_improvement", 0.0)),
            target=True,
        )
        for item in policy["targets"]
    )
    guards = tuple(
        MetricGate(
            item["metric"],
            direction[item["direction"]],
            max_regression=float(item.get("max_regression", 0.0)),
        )
        for item in policy["guards"]
    )
    return PromotionGate(targets, guards)


class RealProbe002ReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        cls.baseline = snapshot(
            cls.data["probe_id"],
            cls.data["cohort"],
            cls.data["evaluator"],
            cls.data["baseline"],
        )
        cls.gate = gate_from_json(cls.data["promotion_policy"])

    def assessment(self, key):
        row = self.data[key]
        candidate = snapshot(
            self.data["probe_id"],
            self.data["cohort"],
            self.data["evaluator"],
            row,
        )
        return self.gate.assess(
            RealityDeltaReceipt(self.baseline, candidate)
        )

    def test_wide_candidate_is_mechanically_rejected(self):
        assessment = self.assessment("wide_candidate")
        self.assertEqual(assessment.decision, PromotionDecision.REJECT)
        self.assertEqual(
            self.data["decisions"]["wide_candidate"]["decision"],
            assessment.decision.value,
        )
        self.assertGreater(
            assessment.normalized_benefits["turn_semantics_execution_rate"],
            0,
        )
        self.assertLess(
            assessment.normalized_benefits["correction_execution_rate"],
            0,
        )

    def test_narrow_candidate_is_mechanically_accepted(self):
        assessment = self.assessment("narrow_candidate")
        self.assertEqual(assessment.decision, PromotionDecision.ACCEPT)
        self.assertEqual(
            self.data["decisions"]["narrow_candidate"]["decision"],
            assessment.decision.value,
        )
        self.assertGreaterEqual(
            assessment.normalized_benefits["turn_semantics_execution_rate"],
            0.05,
        )
        self.assertEqual(
            assessment.normalized_benefits["correction_execution_rate"],
            0.0,
        )


if __name__ == "__main__":
    unittest.main()
