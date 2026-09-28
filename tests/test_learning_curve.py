import json
import unittest
from pathlib import Path

from strataloop.learning_curve import (
    LearningCurvePoint,
    LearningFamilyBudgetGate,
    LearningFamilyDecision,
)


ROOT = Path(__file__).resolve().parents[1]


class LearningCurveGateTests(unittest.TestCase):
    def setUp(self):
        smoke = json.loads(
            (ROOT / "evidence" / "learned-smoke-003.json").read_text(
                encoding="utf-8"
            )
        )
        scaleup = json.loads(
            (ROOT / "evidence" / "learned-scaleup-004.json").read_text(
                encoding="utf-8"
            )
        )
        family = scaleup["family"]["name"]
        self.small = LearningCurvePoint(
            experiment_id=smoke["experiment"],
            family=family,
            train_examples=smoke["adaptation"]["train_turns"],
            steps=smoke["candidate"]["steps"],
            parameters=smoke["candidate"]["parameters"],
            adaptation_wall_time_s=smoke["candidate"]["training_seconds"],
            train_loss=smoke["candidate"]["last_train_loss"],
            dev_loss=smoke["candidate"]["dev_loss"],
            incumbent_score=smoke["metrics"]["baseline"][
                "execution_equivalent_rate"
            ],
            shadow_score=smoke["shadow"][
                "execution_equivalent_rate"
            ],
        )
        self.large = LearningCurvePoint(
            experiment_id=scaleup["experiment"],
            family=family,
            train_examples=scaleup["adaptation"]["train_turns"],
            steps=scaleup["adaptation"]["steps"],
            parameters=scaleup["adaptation"]["parameters"],
            adaptation_wall_time_s=scaleup["adaptation"][
                "training_seconds"
            ],
            train_loss=scaleup["adaptation"]["last_train_loss"],
            dev_loss=scaleup["adaptation"]["dev_loss"],
            incumbent_score=scaleup["heldout_shadow"][
                "incumbent_execution_equivalent_rate"
            ],
            shadow_score=scaleup["heldout_shadow"][
                "shadow_execution_equivalent_rate"
            ],
        )

    def test_real_copy_learning_curve_kills_current_scaling_strategy(self):
        assessment = LearningFamilyBudgetGate().assess(
            (self.small, self.large)
        )

        self.assertEqual(
            assessment.decision,
            LearningFamilyDecision.KILL_CURRENT_SCALING_STRATEGY,
        )
        self.assertTrue(assessment.should_stop_scaling)
        self.assertLess(assessment.dev_loss_delta, 0)
        self.assertLess(assessment.relative_gain_delta, 0)
        self.assertGreater(assessment.train_examples_multiplier, 4.9)
        self.assertEqual(assessment.steps_multiplier, 5.0)
        self.assertGreater(assessment.parameters_multiplier, 2.3)
        self.assertGreater(assessment.wall_time_multiplier, 11.0)

    def test_relative_gain_normalizes_different_incumbent_cohorts(self):
        self.assertAlmostEqual(
            self.small.relative_shadow_gain,
            -0.33333333333333337,
        )
        self.assertAlmostEqual(
            self.large.relative_shadow_gain,
            -0.3870967741935484,
        )
        self.assertAlmostEqual(
            self.large.relative_shadow_gain
            - self.small.relative_shadow_gain,
            -0.053763440860215006,
        )

    def test_family_can_continue_when_shadow_gap_materially_closes(self):
        improved = LearningCurvePoint(
            experiment_id="probe-better",
            family=self.small.family,
            train_examples=self.large.train_examples,
            steps=self.large.steps,
            parameters=self.large.parameters,
            adaptation_wall_time_s=self.large.adaptation_wall_time_s,
            train_loss=3.9,
            dev_loss=3.8,
            incumbent_score=0.90,
            shadow_score=0.62,
        )
        assessment = LearningFamilyBudgetGate(
            min_relative_gain_lift=0.02
        ).assess((self.small, improved))
        self.assertEqual(
            assessment.decision,
            LearningFamilyDecision.CONTINUE,
        )

    def test_family_doubles_down_only_after_beating_incumbent(self):
        winner = LearningCurvePoint(
            experiment_id="probe-winner",
            family=self.small.family,
            train_examples=self.large.train_examples,
            steps=self.large.steps,
            parameters=self.large.parameters,
            adaptation_wall_time_s=self.large.adaptation_wall_time_s,
            train_loss=3.0,
            dev_loss=2.9,
            incumbent_score=0.90,
            shadow_score=0.92,
        )
        assessment = LearningFamilyBudgetGate().assess(
            (self.small, winner)
        )
        self.assertEqual(
            assessment.decision,
            LearningFamilyDecision.DOUBLE_DOWN,
        )


    def test_materialization_protocol_mismatch_blocks_curve_claims(self):
        canonical = LearningCurvePoint(
            experiment_id="canonical",
            family=self.small.family,
            train_examples=self.large.train_examples,
            steps=self.large.steps,
            parameters=self.large.parameters,
            adaptation_wall_time_s=self.large.adaptation_wall_time_s,
            train_loss=3.8,
            dev_loss=3.7,
            incumbent_score=0.96,
            shadow_score=0.90,
            input_protocol="strataloop.probe.materialization.v1",
        )
        with self.assertRaises(ValueError):
            LearningFamilyBudgetGate().assess((self.small, canonical))

    def test_mixed_families_cannot_fake_one_learning_curve(self):
        other = LearningCurvePoint(
            experiment_id="needle",
            family="needle_inspired_v1",
            train_examples=self.large.train_examples,
            steps=self.large.steps,
            parameters=self.large.parameters,
            adaptation_wall_time_s=self.large.adaptation_wall_time_s,
            train_loss=3.0,
            dev_loss=3.0,
            incumbent_score=0.9,
            shadow_score=0.7,
        )
        with self.assertRaises(ValueError):
            LearningFamilyBudgetGate().assess((self.small, other))


if __name__ == "__main__":
    unittest.main()
