import unittest

from strataloop.adapters.learned_candidate import (
    LearnedCandidateEvidenceError,
    LearnedCandidateManifest,
    LearnedPolicyMeasurement,
    learned_policy_contender,
    model_weight_reality_receipt,
)
from strataloop.evidence import ProbeSnapshot
from strataloop.models import ImprovementKind


def manifest():
    return LearnedCandidateManifest(
        candidate_id="copy-a100",
        architecture="schema_copy_v1",
        source_revision="candidate-rev",
        model_sha256="a" * 64,
        model_bytes=1_800_000,
        probe_id="probe-002",
        cohort_sha256="data-sha",
        evaluator_revision="eval-sha",
        probe_runtime_revision="runtime-rev",
        prediction_sha256s=("pred-sha",),
        training_report={"seconds": 120.0, "parameters": 451076},
    )


def measurement(**overrides):
    data = dict(
        probe_id="probe-002",
        data_sha256="data-sha",
        evaluator_revision="eval-sha",
        runtime_revision="runtime-rev",
        predictions_sha256="pred-sha",
        sample_count=290,
        metric="overall_execution_equivalent_rate",
        baseline_value=0.95,
        candidate_value=0.97,
        latency_ms=18.0,
        runtime_ram_mb=96.0,
        adaptation_cost_usd=4.0,
        adaptation_gpu_hours=0.25,
        requires_network=False,
    )
    data.update(overrides)
    return LearnedPolicyMeasurement(**data)


class LearnedCandidateTests(unittest.TestCase):
    def test_manifest_parser_rejects_missing_provenance(self):
        with self.assertRaises(LearnedCandidateEvidenceError):
            LearnedCandidateManifest.from_mapping(
                {
                    "manifest_version": "nluslot.learned_candidate.v1",
                    "candidate_id": "bad",
                    "source_revision": "",
                    "model": {"sha256": "x" * 64},
                }
            )

    def test_weights_candidate_enters_arena_only_from_bound_validation(self):
        contender = learned_policy_contender(manifest(), measurement())

        self.assertEqual(contender.selection_split, "validation")
        self.assertEqual(contender.proposal.kind, ImprovementKind.WEIGHTS)
        self.assertAlmostEqual(contender.proposal.expected_quality_gain, 0.02)
        self.assertEqual(contender.proposal.runtime_ram_mb, 96.0)
        self.assertEqual(contender.proposal.details["model_sha256"], "a" * 64)
        self.assertEqual(contender.proposal.adaptation_wall_time_s, 120.0)

    def test_cohort_mismatch_is_rejected(self):
        with self.assertRaises(LearnedCandidateEvidenceError):
            learned_policy_contender(
                manifest(),
                measurement(data_sha256="other-data"),
            )

    def test_evaluator_mismatch_is_rejected(self):
        with self.assertRaises(LearnedCandidateEvidenceError):
            learned_policy_contender(
                manifest(),
                measurement(evaluator_revision="other-eval"),
            )


    def test_runtime_revision_mismatch_is_rejected(self):
        with self.assertRaises(LearnedCandidateEvidenceError):
            learned_policy_contender(
                manifest(),
                measurement(runtime_revision="other-runtime"),
            )

    def test_unbound_prediction_file_is_rejected(self):
        with self.assertRaises(LearnedCandidateEvidenceError):
            learned_policy_contender(
                manifest(),
                measurement(predictions_sha256="other-pred"),
            )

    def test_reality_receipt_explicitly_records_model_weight_change(self):
        baseline = ProbeSnapshot(
            probe_id="probe-002",
            data_sha256="data-sha",
            predictions_sha256="baseline-pred",
            source_revision="runtime-rev",
            evaluator_revision="eval-sha",
            sample_count=290,
            metrics={"quality": 0.95},
        )
        candidate = ProbeSnapshot(
            probe_id="probe-002",
            data_sha256="data-sha",
            predictions_sha256="pred-sha",
            source_revision="runtime-rev",
            evaluator_revision="eval-sha",
            sample_count=290,
            metrics={"quality": 0.97},
        )

        receipt = model_weight_reality_receipt(
            baseline,
            candidate,
            manifest(),
        )

        self.assertTrue(receipt.comparable)
        self.assertTrue(receipt.claims_model_improvement())
        self.assertAlmostEqual(receipt.metric_delta("quality"), 0.02)

    def test_receipt_cannot_claim_model_change_from_unbound_predictions(self):
        baseline = ProbeSnapshot(
            probe_id="probe-002",
            data_sha256="data-sha",
            predictions_sha256="baseline-pred",
            source_revision="baseline-rev",
            evaluator_revision="eval-sha",
            sample_count=290,
            metrics={"quality": 0.95},
        )
        candidate = ProbeSnapshot(
            probe_id="probe-002",
            data_sha256="data-sha",
            predictions_sha256="unbound",
            source_revision="runtime-rev",
            evaluator_revision="eval-sha",
            sample_count=290,
            metrics={"quality": 0.97},
        )

        with self.assertRaises(LearnedCandidateEvidenceError):
            model_weight_reality_receipt(
                baseline,
                candidate,
                manifest(),
            )


    def test_receipt_rejects_runtime_change_as_model_improvement(self):
        baseline = ProbeSnapshot(
            probe_id="probe-002",
            data_sha256="data-sha",
            predictions_sha256="baseline-pred",
            source_revision="runtime-a",
            evaluator_revision="eval-sha",
            sample_count=290,
            metrics={"quality": 0.95},
        )
        candidate = ProbeSnapshot(
            probe_id="probe-002",
            data_sha256="data-sha",
            predictions_sha256="pred-sha",
            source_revision="runtime-b",
            evaluator_revision="eval-sha",
            sample_count=290,
            metrics={"quality": 0.97},
        )
        with self.assertRaises(LearnedCandidateEvidenceError):
            model_weight_reality_receipt(
                baseline,
                candidate,
                manifest(),
            )


if __name__ == "__main__":
    unittest.main()
