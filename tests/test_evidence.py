import unittest

from strataloop.evidence import (
    ChangeKind,
    NonComparableEvidenceError,
    ProbeSnapshot,
    RealityChange,
    RealityDeltaReceipt,
)


def snapshot(
    *,
    data="data-a",
    predictions="pred-a",
    source="rev-a",
    evaluator="eval-v1",
    score=0.8,
    count=29,
):
    return ProbeSnapshot(
        probe_id="probe-1",
        data_sha256=data,
        predictions_sha256=predictions,
        source_revision=source,
        evaluator_revision=evaluator,
        sample_count=count,
        metrics={"plan_exact_rate": score},
    )


class RealityDeltaTests(unittest.TestCase):
    def test_same_probe_and_evaluator_allows_numeric_delta(self):
        receipt = RealityDeltaReceipt(
            snapshot(score=0.8),
            snapshot(
                predictions="pred-b",
                source="rev-b",
                score=0.9,
            ),
            changes=[
                RealityChange(
                    ChangeKind.SEMANTIC_POLICY,
                    "reasoner",
                    "changed semantic policy",
                )
            ],
        )
        self.assertTrue(receipt.comparable)
        self.assertAlmostEqual(
            receipt.metric_delta("plan_exact_rate"),
            0.1,
        )

    def test_evaluator_change_blocks_metric_laundering(self):
        receipt = RealityDeltaReceipt(
            snapshot(score=0.80, evaluator="eval-v1"),
            snapshot(
                predictions="pred-b",
                source="rev-b",
                evaluator="eval-v2",
                score=1.0,
            ),
            changes=[
                RealityChange(
                    ChangeKind.EVALUATOR,
                    "runtime_benchmark",
                    "split planning from execution availability",
                )
            ],
        )
        self.assertFalse(receipt.comparable)
        with self.assertRaises(NonComparableEvidenceError):
            receipt.metric_delta("plan_exact_rate")

    def test_data_change_blocks_numeric_delta(self):
        receipt = RealityDeltaReceipt(
            snapshot(data="data-a"),
            snapshot(data="data-b", predictions="pred-b"),
        )
        self.assertFalse(receipt.same_cohort)
        with self.assertRaises(NonComparableEvidenceError):
            receipt.metric_delta("plan_exact_rate")

    def test_runtime_fix_does_not_imply_model_improvement(self):
        receipt = RealityDeltaReceipt(
            snapshot(),
            snapshot(predictions="pred-b", source="rev-b"),
            changes=[
                RealityChange(
                    ChangeKind.RUNTIME_CAPABILITY,
                    "automation_runtime",
                    "register automation rules",
                    evidence=("runtime_action=SCHEDULE",),
                ),
                RealityChange(
                    ChangeKind.ADAPTER,
                    "tool_call",
                    "normalize SetPosition property",
                ),
            ],
        )
        self.assertFalse(receipt.claims_model_improvement())
        self.assertEqual(
            receipt.evidence_for(ChangeKind.RUNTIME_CAPABILITY),
            ("runtime_action=SCHEDULE",),
        )

    def test_model_improvement_requires_explicit_weight_change(self):
        receipt = RealityDeltaReceipt(
            snapshot(),
            snapshot(predictions="pred-b", source="weights-b"),
            changes=[
                RealityChange(
                    ChangeKind.MODEL_WEIGHTS,
                    "student_model",
                    "new trained checkpoint",
                    before_revision="weights-a",
                    after_revision="weights-b",
                )
            ],
        )
        self.assertTrue(receipt.claims_model_improvement())


if __name__ == "__main__":
    unittest.main()
