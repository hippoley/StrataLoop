import json
import unittest
from pathlib import Path

from strataloop.representation_gate import (
    RepresentationDecision,
    RepresentationGate,
    StructuralCollapseObservation,
)


ROOT = Path(__file__).resolve().parents[1]


class RepresentationGateTests(unittest.TestCase):
    def test_real_copy_and_needle_shared_collapse_changes_objective(self):
        needle = json.loads(
            (ROOT / "evidence" / "needle-challenger-005.json").read_text(
                encoding="utf-8"
            )
        )
        teacher_rate = needle["interpretation"][
            "teacher_train_nonempty_frame_rate"
        ]
        copy_obs = StructuralCollapseObservation(
            family="schema_copy_v1",
            teacher_nonempty_frame_rate=teacher_rate,
            predicted_nonempty_frame_rate=0.0,
            shadow_score=needle["copy_probe_004"][
                "shadow_execution_equivalent_rate"
            ],
            raw_prediction_unique_count=needle["copy_probe_004"][
                "raw_prediction_unique_count"
            ],
        )
        needle_obs = StructuralCollapseObservation(
            family="needle_inspired_v1",
            teacher_nonempty_frame_rate=teacher_rate,
            predicted_nonempty_frame_rate=0.0,
            shadow_score=needle["needle"][
                "shadow_execution_equivalent_rate"
            ],
            raw_prediction_unique_count=needle["needle"][
                "raw_prediction_unique_count"
            ],
        )

        assessment = RepresentationGate().assess(
            (copy_obs, needle_obs)
        )

        self.assertEqual(
            assessment.decision,
            RepresentationDecision.CHANGE_OBJECTIVE_OR_REPRESENTATION,
        )
        self.assertEqual(
            assessment.teacher_nonempty_frame_rate,
            139 / 144,
        )
        self.assertEqual(
            assessment.max_predicted_nonempty_frame_rate,
            0.0,
        )
        self.assertEqual(assessment.shadow_score_spread, 0.0)

    def test_backbone_search_stays_live_when_one_family_breaks_collapse(self):
        observations = (
            StructuralCollapseObservation(
                family="a",
                teacher_nonempty_frame_rate=0.95,
                predicted_nonempty_frame_rate=0.0,
                shadow_score=0.52,
                raw_prediction_unique_count=1,
            ),
            StructuralCollapseObservation(
                family="b",
                teacher_nonempty_frame_rate=0.95,
                predicted_nonempty_frame_rate=0.40,
                shadow_score=0.70,
                raw_prediction_unique_count=20,
            ),
        )
        assessment = RepresentationGate().assess(observations)
        self.assertEqual(
            assessment.decision,
            RepresentationDecision.CONTINUE_FAMILY_SEARCH,
        )


if __name__ == "__main__":
    unittest.main()
