import unittest

from strataloop.adapters.edge_profile import (
    EdgeRuntimeProfile,
    bind_edge_profile,
)
from strataloop.adapters.learned_candidate import (
    LearnedCandidateEvidenceError,
    LearnedCandidateManifest,
    LearnedPolicyMeasurement,
)
from strataloop.models import (
    AdaptationBudget,
    LearningBudget,
    RuntimeBudget,
)


def manifest():
    return LearnedCandidateManifest(
        candidate_id="copy-a100",
        architecture="schema_copy_v1",
        source_revision="train-rev",
        model_sha256="a" * 64,
        model_bytes=1_800_000,
        probe_id="probe-002",
        cohort_sha256="data-sha",
        evaluator_revision="eval-sha",
        probe_runtime_revision="runtime-rev",
        prediction_sha256s=("pred-sha",),
        training_report=None,
    )


def measurement():
    return LearnedPolicyMeasurement(
        probe_id="probe-002",
        data_sha256="data-sha",
        evaluator_revision="eval-sha",
        runtime_revision="runtime-rev",
        predictions_sha256="pred-sha",
        sample_count=290,
        metric="quality",
        baseline_value=0.90,
        candidate_value=0.93,
        latency_ms=999.0,
        runtime_ram_mb=999.0,
    )


def profile(**overrides):
    data = dict(
        model_sha256="a" * 64,
        data_sha256="b" * 64,
        cases=32,
        p95_latency_ms=42.5,
        peak_rss_mb=128.0,
        energy_per_case_mj=None,
        ttft_ms=None,
        ttft_supported=False,
        host={"machine": "x86_64"},
    )
    data.update(overrides)
    return EdgeRuntimeProfile(**data)


class EdgeRuntimeProfileTests(unittest.TestCase):
    def test_measured_cost_replaces_manual_estimates(self):
        bound = bind_edge_profile(manifest(), measurement(), profile())
        self.assertEqual(bound.latency_ms, 42.5)
        self.assertEqual(bound.runtime_ram_mb, 128.0)
        self.assertIsNone(bound.runtime_energy_mj)

    def test_profile_from_mapping_preserves_null_energy_and_ttft(self):
        parsed = EdgeRuntimeProfile.from_mapping(
            {
                "measurement_version": "nluslot.edge_profile.v1",
                "model": {"sha256": "a" * 64},
                "data": {"sha256": "b" * 64, "cases": 16},
                "host": {"machine": "arm64"},
                "runtime": {
                    "peak_rss_mb": 77.0,
                    "latency": {"p95_ms": 11.0},
                    "energy_per_case_mj": None,
                    "ttft_ms": None,
                    "ttft_supported": False,
                },
            }
        )
        self.assertEqual(parsed.cases, 16)
        self.assertEqual(parsed.p95_latency_ms, 11.0)
        self.assertIsNone(parsed.energy_per_case_mj)
        self.assertFalse(parsed.ttft_supported)

    def test_model_mismatch_is_rejected(self):
        with self.assertRaises(LearnedCandidateEvidenceError):
            bind_edge_profile(
                manifest(),
                measurement(),
                profile(model_sha256="c" * 64),
            )

    def test_measured_runtime_can_make_candidate_infeasible(self):
        bound = bind_edge_profile(
            manifest(),
            measurement(),
            profile(p95_latency_ms=120.0, peak_rss_mb=300.0),
        )
        contender = __import__(
            "strataloop.adapters.learned_candidate",
            fromlist=["learned_policy_contender"],
        ).learned_policy_contender(manifest(), bound)
        budget = LearningBudget(
            runtime=RuntimeBudget(
                max_latency_ms=100.0,
                max_ram_mb=256.0,
            ),
            adaptation=AdaptationBudget(max_cost_usd=10.0),
        )
        self.assertFalse(contender.proposal.feasible(budget))


if __name__ == "__main__":
    unittest.main()
