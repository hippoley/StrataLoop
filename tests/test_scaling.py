import unittest

from strataloop.scaling import (
    LearningCurveGate,
    LearningCurvePoint,
    ScalingAction,
)


def point(
    experiment,
    *,
    score,
    incumbent=0.875,
    train_examples=29,
    train_homes=1,
    steps=6,
    seconds=25.0,
    p95=46.0,
    rss=272.0,
):
    return LearningCurvePoint(
        experiment_id=experiment,
        architecture="schema_copy_v1",
        model_sha256="a" * 64,
        train_examples=train_examples,
        train_homes=train_homes,
        optimizer_steps=steps,
        adaptation_seconds=seconds,
        shadow_score=score,
        incumbent_score=incumbent,
        runtime_p95_ms=p95,
        peak_rss_mb=rss,
        validation_homes=10,
        validation_examples=96,
    )


class LearningCurveGateTests(unittest.TestCase):
    def test_first_point_requires_one_more_measured_budget_rung(self):
        decision = LearningCurveGate().decide(
            [point("probe-003", score=0.5416666667)]
        )
        self.assertEqual(
            decision.action,
            ScalingAction.COLLECT_NEXT_POINT,
        )

    def test_meaningful_gap_closure_allows_double_down(self):
        gate = LearningCurveGate(
            min_score_gain=0.03,
            min_gap_fraction_closed=0.10,
        )
        decision = gate.decide(
            [
                point("small", score=0.54, seconds=25),
                point(
                    "larger",
                    score=0.64,
                    train_examples=140,
                    train_homes=6,
                    steps=30,
                    seconds=80,
                ),
            ]
        )
        self.assertEqual(decision.action, ScalingAction.DOUBLE_DOWN)
        self.assertAlmostEqual(decision.score_gain, 0.10)
        self.assertGreater(decision.gap_closed, 0)

    def test_flat_scaleup_switches_architecture_instead_of_spending_more(self):
        decision = LearningCurveGate().decide(
            [
                point("small", score=0.5417, seconds=25),
                point(
                    "larger",
                    score=0.55,
                    train_examples=140,
                    train_homes=6,
                    steps=30,
                    seconds=90,
                ),
            ]
        )
        self.assertEqual(
            decision.action,
            ScalingAction.SWITCH_ARCHITECTURE,
        )

    def test_two_consecutive_stalls_kill_branch(self):
        gate = LearningCurveGate(max_points_without_progress=2)
        decision = gate.decide(
            [
                point("p1", score=0.54, seconds=25),
                point("p2", score=0.55, steps=30, seconds=80),
                point("p3", score=0.56, steps=100, seconds=200),
            ]
        )
        self.assertEqual(decision.action, ScalingAction.KILL_BRANCH)

    def test_candidate_that_beats_incumbent_enters_shadow_arena(self):
        decision = LearningCurveGate().decide(
            [
                point("small", score=0.54),
                point("winner", score=0.90, steps=30, seconds=80),
            ]
        )
        self.assertEqual(
            decision.action,
            ScalingAction.ENTER_SHADOW_ARENA,
        )

    def test_runtime_regression_can_force_architecture_switch(self):
        gate = LearningCurveGate(
            min_score_gain=0.01,
            min_gap_fraction_closed=0.01,
            max_runtime_regression_ms=20,
        )
        decision = gate.decide(
            [
                point("small", score=0.54, p95=45),
                point("larger", score=0.70, p95=80, seconds=90),
            ]
        )
        self.assertEqual(
            decision.action,
            ScalingAction.SWITCH_ARCHITECTURE,
        )


if __name__ == "__main__":
    unittest.main()
