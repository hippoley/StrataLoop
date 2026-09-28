import json
import tempfile
import unittest
from pathlib import Path

from strataloop.adapters.learned_smoke import LearnedSmokeEvidence
from strataloop.arena import ArenaDecisionKind
from strataloop.models import ImprovementKind, ResourceBudget


class LearnedSmokeEvidenceTests(unittest.TestCase):
    def write(self, root, name, payload):
        path = root / name
        path.write_text(
            json.dumps(payload, ensure_ascii=False),
            encoding="utf-8",
        )
        return path

    def fixture(self, root):
        comparison = {
            "experiment": "strataloop-learned-smoke-003",
            "cohort_sha256": "c" * 64,
            "turns": 96,
            "baseline": {
                "predictions_sha256": "b" * 64,
                "metrics": {
                    "execution_equivalent_rate": 0.90,
                },
            },
            "candidate": {
                "predictions_sha256": "d" * 64,
                "metrics": {
                    "execution_equivalent_rate": 0.91,
                },
            },
            "weight_path_observation": {
                "artifact_changed": True,
                "observable_behavior_change": True,
                "behaviorally_changed_turn_count": 3,
                "trace_only_changed_turn_count": 9,
                "neural_parsed": 12,
                "neural_selected": 3,
                "gate": {
                    "parsed": 12,
                    "reachable_by_shape": 3,
                    "unreachable_by_shape": 9,
                },
                "gate_assessment": "some_parsed_neural_shapes_unreachable",
                "shadow": {
                    "execution_equivalent_rate": 0.88,
                    "tool_call_exact_rate": 0.87,
                    "unsafe_proposal_rate": 0.01,
                    "unexpected_tool_call_rate": 0.0,
                },
                "shadow_assessment": "shadow_worse_than_incumbent",
                "interpretation": "neural_proposals_changed_heldout_behavior",
            },
        }
        manifest = {
            "manifest_version": "nluslot.learned_candidate.v2",
            "candidate_id": "teacher-smoke",
            "architecture": "schema_copy_v1",
            "source_revision": "training-rev",
            "python_version": "3.11",
            "torch_version": "2.x",
            "model": {
                "path": "model.pt",
                "sha256": "a" * 64,
                "bytes": 1234,
            },
            "training_report": {
                "seconds": 2.5,
                "parameters": 1000,
            },
            "training_data": [],
            "evaluation_data": [],
            "predictions": [
                {
                    "path": "candidate_predictions.jsonl",
                    "sha256": "d" * 64,
                    "bytes": 999,
                }
            ],
            "probe_id": "strataloop-reality-probe-003",
            "cohort_sha256": "c" * 64,
            "evaluator_revision": "eval-rev",
            "probe_runtime_revision": "runtime-rev",
            "notes": [],
        }
        profile = {
            "measurement_version": "nluslot.edge_profile.v1",
            "model": {
                "sha256": "a" * 64,
            },
            "data": {
                "sha256": "c" * 64,
                "cases": 96,
            },
            "host": {"machine": "x86_64"},
            "runtime": {
                "peak_rss_mb": 88.0,
                "latency": {"p95_ms": 24.0},
                "energy_per_case_mj": None,
                "ttft_ms": None,
                "ttft_supported": False,
            },
        }
        return (
            self.write(root, "comparison.json", comparison),
            self.write(root, "manifest.json", manifest),
            self.write(root, "edge_profile.json", profile),
        )

    def test_smoke_artifacts_become_weights_contender_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            comparison, manifest, profile = self.fixture(root)
            evidence = LearnedSmokeEvidence.from_files(
                comparison_path=comparison,
                manifest_path=manifest,
                edge_profile_path=profile,
            )

            self.assertTrue(evidence.observable_weight_effect)
            contender = evidence.contender()
            self.assertEqual(contender.proposal.kind, ImprovementKind.WEIGHTS)
            self.assertAlmostEqual(
                contender.proposal.expected_quality_gain,
                0.01,
            )
            self.assertEqual(contender.proposal.latency_ms, 24.0)
            self.assertEqual(contender.proposal.runtime_ram_mb, 88.0)

            decision = evidence.arena_decision(
                ResourceBudget(
                    max_latency_ms=100,
                    max_ram_mb=256,
                    max_adaptation_cost_usd=2,
                )
            )
            self.assertEqual(
                decision.kind,
                ArenaDecisionKind.SELECT_CANDIDATE,
            )

            receipt = evidence.reality_receipt()
            self.assertTrue(receipt.comparable)
            self.assertTrue(receipt.claims_model_improvement())
            self.assertAlmostEqual(
                receipt.metric_delta("execution_equivalent_rate"),
                0.01,
            )


    def test_trace_only_artifact_change_is_not_a_weight_effect(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            comparison, manifest, profile = self.fixture(root)
            raw = json.loads(comparison.read_text(encoding="utf-8"))
            raw["weight_path_observation"].update(
                {
                    "artifact_changed": True,
                    "observable_behavior_change": False,
                    "behaviorally_changed_turn_count": 0,
                    "trace_only_changed_turn_count": 96,
                    "neural_parsed": 96,
                    "neural_selected": 0,
                    "interpretation": (
                        "neural_trace_present_but_final_behavior_identical_after_repair"
                    ),
                }
            )
            raw["candidate"]["metrics"]["execution_equivalent_rate"] = 0.90
            comparison.write_text(json.dumps(raw), encoding="utf-8")

            evidence = LearnedSmokeEvidence.from_files(
                comparison_path=comparison,
                manifest_path=manifest,
                edge_profile_path=profile,
            )
            self.assertFalse(evidence.observable_weight_effect)
            decision = evidence.arena_decision(
                ResourceBudget(
                    max_latency_ms=100,
                    max_ram_mb=256,
                    max_adaptation_cost_usd=2,
                )
            )
            self.assertEqual(
                decision.kind,
                ArenaDecisionKind.KEEP_INCUMBENT,
            )


    def test_weaker_shadow_candidate_loses_before_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            comparison, manifest, profile = self.fixture(root)
            raw = json.loads(comparison.read_text(encoding="utf-8"))
            raw["baseline"]["metrics"]["execution_equivalent_rate"] = 0.875
            raw["candidate"]["metrics"]["execution_equivalent_rate"] = 0.875
            raw["weight_path_observation"].update(
                {
                    "observable_behavior_change": False,
                    "behaviorally_changed_turn_count": 0,
                    "trace_only_changed_turn_count": 96,
                    "neural_selected": 0,
                    "gate": {
                        "parsed": 96,
                        "reachable_by_shape": 0,
                        "unreachable_by_shape": 96,
                    },
                    "gate_assessment": "all_parsed_neural_shapes_unreachable",
                    "shadow": {
                        "execution_equivalent_rate": 0.5416666666666666,
                        "tool_call_exact_rate": 0.5416666666666666,
                        "unsafe_proposal_rate": 0.0,
                        "unexpected_tool_call_rate": 0.0,
                    },
                    "shadow_assessment": "shadow_worse_than_incumbent",
                }
            )
            comparison.write_text(json.dumps(raw), encoding="utf-8")

            evidence = LearnedSmokeEvidence.from_files(
                comparison_path=comparison,
                manifest_path=manifest,
                edge_profile_path=profile,
            )

            self.assertAlmostEqual(evidence.shadow_gain, -1 / 3)
            self.assertEqual(
                evidence.authority_diagnosis,
                "authority_gate_unreachable_but_current_shadow_is_weaker",
            )
            decision = evidence.shadow_arena_decision(
                ResourceBudget(
                    max_latency_ms=100,
                    max_ram_mb=256,
                    max_adaptation_cost_usd=2,
                )
            )
            self.assertEqual(
                decision.kind,
                ArenaDecisionKind.KEEP_INCUMBENT,
            )
            self.assertFalse(decision.changed)

    def test_unbound_candidate_prediction_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            comparison, manifest, profile = self.fixture(root)
            raw = json.loads(manifest.read_text(encoding="utf-8"))
            raw["predictions"][0]["sha256"] = "e" * 64
            manifest.write_text(json.dumps(raw), encoding="utf-8")

            with self.assertRaises(ValueError):
                LearnedSmokeEvidence.from_files(
                    comparison_path=comparison,
                    manifest_path=manifest,
                    edge_profile_path=profile,
                )


if __name__ == "__main__":
    unittest.main()
