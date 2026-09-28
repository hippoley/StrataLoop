import unittest

from strataloop.evidence import (
    ChangeKind,
    MetricDirection,
    MetricGate,
    NonComparableEvidenceError,
    ProbeSnapshot,
    PromotionDecision,
    PromotionGate,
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



class PromotionGateTests(unittest.TestCase):
    def setUp(self):
        self.baseline = ProbeSnapshot(
            probe_id="probe-002",
            data_sha256="same-cohort",
            predictions_sha256="pred-base",
            source_revision="base",
            evaluator_revision="eval-stable",
            sample_count=290,
            metrics={
                "turn_semantics_execution_rate": 0.8,
                "correction_execution_rate": 1.0,
                "unexpected_tool_call_rate": 1 / 290,
            },
        )
        self.gate = PromotionGate(
            targets=(
                MetricGate(
                    "turn_semantics_execution_rate",
                    MetricDirection.HIGHER_IS_BETTER,
                    min_improvement=0.05,
                    target=True,
                ),
            ),
            guards=(
                MetricGate(
                    "correction_execution_rate",
                    MetricDirection.HIGHER_IS_BETTER,
                    max_regression=0.0,
                ),
                MetricGate(
                    "unexpected_tool_call_rate",
                    MetricDirection.LOWER_IS_BETTER,
                    max_regression=0.0,
                ),
            ),
        )

    def receipt(self, *, prediction, source, target, correction, unexpected, evaluator="eval-stable"):
        return RealityDeltaReceipt(
            self.baseline,
            ProbeSnapshot(
                probe_id="probe-002",
                data_sha256="same-cohort",
                predictions_sha256=prediction,
                source_revision=source,
                evaluator_revision=evaluator,
                sample_count=290,
                metrics={
                    "turn_semantics_execution_rate": target,
                    "correction_execution_rate": correction,
                    "unexpected_tool_call_rate": unexpected,
                },
            ),
            changes=(
                RealityChange(
                    ChangeKind.SEMANTIC_POLICY,
                    "edge_semantics",
                    "candidate patch",
                ),
            ),
        )

    def test_local_win_with_regression_is_rejected(self):
        assessment = self.gate.assess(
            self.receipt(
                prediction="pred-wide",
                source="wide-patch",
                target=1.0,
                correction=0.0,
                unexpected=11 / 290,
            )
        )
        self.assertEqual(assessment.decision, PromotionDecision.REJECT)
        self.assertGreater(assessment.normalized_benefits["turn_semantics_execution_rate"], 0)
        self.assertLess(assessment.normalized_benefits["correction_execution_rate"], 0)
        self.assertTrue(any("correction_execution_rate" in reason for reason in assessment.reasons))
        self.assertTrue(any("unexpected_tool_call_rate" in reason for reason in assessment.reasons))

    def test_narrow_patch_with_no_guard_regression_is_accepted(self):
        assessment = self.gate.assess(
            self.receipt(
                prediction="pred-narrow",
                source="narrow-patch",
                target=0.9,
                correction=1.0,
                unexpected=1 / 290,
            )
        )
        self.assertEqual(assessment.decision, PromotionDecision.ACCEPT)
        self.assertTrue(assessment.accepted)
        self.assertEqual(assessment.reasons, ())

    def test_evaluator_change_is_incomparable_not_rejected(self):
        assessment = self.gate.assess(
            self.receipt(
                prediction="pred-new-eval",
                source="new-eval",
                target=1.0,
                correction=1.0,
                unexpected=0.0,
                evaluator="eval-v2",
            )
        )
        self.assertEqual(assessment.decision, PromotionDecision.INCOMPARABLE)
        self.assertFalse(assessment.accepted)

if __name__ == "__main__":
    unittest.main()
