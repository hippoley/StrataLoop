import json
import unittest
from pathlib import Path

from strataloop.arena import (
    ArenaContender,
    ArenaDecisionKind,
    FamilyArena,
)
from strataloop.models import (
    AdaptationBudget,
    ImprovementKind,
    ImprovementProposal,
    LearningBudget,
    RuntimeBudget,
)


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "learned-smoke-003.json"


class RealLearnedSmoke003Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_probe_is_home_disjoint_and_behaviorally_neutral(self):
        data = self.data
        self.assertEqual(data["probe"]["turns"], 96)
        self.assertEqual(data["probe"]["homes"], 10)
        self.assertEqual(data["probe"]["home_overlap_with_adaptation"], 0)
        self.assertEqual(data["probe"]["turn_overlap_with_adaptation"], 0)
        self.assertTrue(data["behavior"]["artifact_changed"])
        self.assertFalse(data["behavior"]["observable_behavior_change"])
        self.assertEqual(data["behavior"]["behaviorally_changed_turns"], 0)
        self.assertEqual(data["behavior"]["trace_only_changed_turns"], 96)
        self.assertEqual(
            data["behavior"]["field_change_counts"],
            {
                "request_ir": 0,
                "graph_delta": 0,
                "runtime_metrics": 0,
                "final_reasoning_request": 0,
            },
        )

    def test_real_weight_candidate_mechanically_keeps_incumbent(self):
        data = self.data
        candidate = ArenaContender(
            contender_id=f'weights:{data["candidate"]["candidate_id"]}',
            provider="nluslot.schema_copy_v1",
            proposal=ImprovementProposal(
                kind=ImprovementKind.WEIGHTS,
                hypothesis=(
                    "teacher-distilled weights improve execution-equivalent "
                    "behavior on home-disjoint Probe 003"
                ),
                target_component="semantic_policy",
                expected_quality_gain=float(
                    data["metrics"]["selected_system_execution_equivalent_gain"]
                ),
                latency_ms=float(
                    data["edge_profile"]["combined_p95_ms"]
                ),
                runtime_ram_mb=float(
                    data["edge_profile"]["peak_rss_mb"]
                ),
                adaptation_wall_time_s=float(
                    data["candidate"]["training_seconds"]
                ),
                reversible=True,
                details={
                    "model_sha256": data["candidate"]["model_sha256"],
                    "cohort_sha256": data["probe"]["cohort_sha256"],
                },
            ),
            selection_split="validation",
            artifact=data["candidate"]["manifest_sha256"],
        )
        budget = LearningBudget(
            runtime=RuntimeBudget(
                max_latency_ms=250.0,
                max_ram_mb=512.0,
                offline_first=True,
            ),
            adaptation=AdaptationBudget(
                max_cost_usd=1.0,
                max_wall_time_s=60.0,
            ),
        )

        decision = FamilyArena().decide((candidate,), budget)

        self.assertEqual(
            decision.kind,
            ArenaDecisionKind.KEEP_INCUMBENT,
        )
        self.assertFalse(decision.changed)
        self.assertIsNone(decision.selection)
        self.assertIn("quality gain", decision.reason)
        self.assertEqual(
            data["arena"]["selected_system_decision"],
            decision.kind.value,
        )
        self.assertFalse(data["arena"]["production_promoted"])


    def test_raw_weight_shadow_loses_before_authority_promotion(self):
        data = self.data
        self.assertEqual(data["authority_gate"]["unreachable_by_shape"], 96)
        self.assertEqual(data["authority_gate"]["reachable_by_shape"], 0)
        self.assertAlmostEqual(
            data["shadow"]["execution_equivalent_rate"],
            0.5416666666666666,
        )
        self.assertAlmostEqual(
            data["shadow"]["execution_equivalent_delta_vs_incumbent"],
            -1 / 3,
        )

        shadow = ArenaContender(
            contender_id=f'shadow:weights:{data["candidate"]["candidate_id"]}',
            provider="nluslot.schema_copy_v1",
            proposal=ImprovementProposal(
                kind=ImprovementKind.WEIGHTS,
                hypothesis="raw neural shadow must beat incumbent before authority",
                target_component="semantic_policy",
                expected_quality_gain=float(
                    data["shadow"]["execution_equivalent_delta_vs_incumbent"]
                ),
                latency_ms=float(data["edge_profile"]["combined_p95_ms"]),
                runtime_ram_mb=float(data["edge_profile"]["peak_rss_mb"]),
                adaptation_wall_time_s=float(
                    data["candidate"]["training_seconds"]
                ),
                reversible=True,
            ),
            selection_split="validation",
        )
        decision = FamilyArena().decide(
            (shadow,),
            LearningBudget(
                runtime=RuntimeBudget(
                    max_latency_ms=250.0,
                    max_ram_mb=512.0,
                ),
                adaptation=AdaptationBudget(
                    max_cost_usd=1.0,
                    max_wall_time_s=60.0,
                ),
            ),
        )
        self.assertEqual(
            decision.kind,
            ArenaDecisionKind.KEEP_INCUMBENT,
        )
        self.assertEqual(
            data["arena"]["shadow_candidate_decision"],
            decision.kind.value,
        )
        self.assertEqual(
            data["arena"]["authority_action"],
            "do_not_relax_gate_for_current_candidate",
        )

    def test_file_level_change_is_not_promoted_as_model_improvement(self):
        data = self.data
        self.assertNotEqual(
            data["probe"]["baseline_predictions_sha256"],
            data["probe"]["candidate_predictions_sha256"],
        )
        self.assertEqual(
            data["metrics"]["baseline"],
            data["metrics"]["candidate_after_production_gate"],
        )
        self.assertEqual(
            data["metrics"]["selected_system_execution_equivalent_gain"],
            0.0,
        )


if __name__ == "__main__":
    unittest.main()
