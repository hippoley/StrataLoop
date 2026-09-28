import unittest

from strataloop.reality_router import (
    ProbeDiagnosis,
    RealityAction,
    RealityRouter,
)


class RealityRouterTests(unittest.TestCase):
    def setUp(self):
        self.router = RealityRouter()

    def test_safety_preempts_learning(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "probe",
                100,
                semantic_failures=20,
                safety_violations=1,
            )
        )
        self.assertEqual(decision.primary, RealityAction.FIX_SAFETY)
        self.assertFalse(decision.should_learn)

    def test_evaluator_gap_is_not_model_failure(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "scene-lowering",
                29,
                evaluator_gaps=1,
            )
        )
        self.assertEqual(decision.primary, RealityAction.FIX_EVALUATOR)

    def test_runtime_capability_gap_is_not_prompt_training(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "automation-before-fix",
                29,
                runtime_capability_gaps=1,
            )
        )
        self.assertEqual(decision.primary, RealityAction.FIX_RUNTIME)

    def test_adapter_drift_is_fixed_before_learning(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "set-position",
                29,
                adapter_gaps=1,
            )
        )
        self.assertEqual(decision.primary, RealityAction.FIX_ADAPTER)


    def test_degenerate_learning_signal_expands_probe_before_training(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "streaming-commit-signal-audit",
                456,
                home_count=12,
                semantic_failures=5,
                learning_signal_gaps=1,
            )
        )
        self.assertEqual(decision.primary, RealityAction.EXPAND_PROBE)
        self.assertFalse(decision.should_learn)


    def test_saturated_benchmark_expands_probe_instead_of_training(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "probe-002-speech-aware",
                290,
                home_count=12,
                benchmark_headroom_gaps=1,
            )
        )
        self.assertEqual(decision.primary, RealityAction.EXPAND_PROBE)
        self.assertFalse(decision.should_learn)
        self.assertIn("no actionable failures", decision.reason)

    def test_only_residual_semantic_failures_enter_learning_router(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "semantic",
                290,
                home_count=12,
                semantic_failures=7,
            )
        )
        self.assertEqual(decision.primary, RealityAction.LEARN)
        self.assertTrue(decision.should_learn)

    def test_green_small_probe_expands_instead_of_over_optimizing(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "green-probe",
                29,
                home_count=1,
            )
        )
        self.assertEqual(decision.primary, RealityAction.EXPAND_PROBE)

    def test_final_probe_restores_missing_state_before_claiming_completion(self):
        # Reality Probe 001 final state: no semantic/safety/runtime/adapter
        # failures, but one QueryState case had no fresh state evidence.
        decision = self.router.decide(
            ProbeDiagnosis(
                "nluslot-public-dev-probe-001",
                29,
                home_count=1,
                environment_gaps=1,
            )
        )
        self.assertEqual(
            decision.primary,
            RealityAction.RESTORE_ENVIRONMENT,
        )
        self.assertEqual(
            decision.follow_ups,
            (RealityAction.EXPAND_PROBE,),
        )

    def test_promotion_requires_explicit_production_verification(self):
        decision = self.router.decide(
            ProbeDiagnosis(
                "field-probe",
                1000,
                home_count=20,
                production_verified=True,
            )
        )
        self.assertEqual(decision.primary, RealityAction.PROMOTE)


if __name__ == "__main__":
    unittest.main()
