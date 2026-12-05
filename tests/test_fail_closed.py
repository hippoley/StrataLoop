import unittest
from dataclasses import replace

from strataloop.models import (
    AdaptationBudget, RuntimeBudget, LearningBudget,
    ImprovementKind, ImprovementProposal,
)
from strataloop.evidence import (
    ProbeSnapshot, RealityDeltaReceipt, MetricGate, MetricDirection,
    PromotionGate, PromotionDecision,
)
from strataloop.reality_router import ProbeDiagnosis, RealityAction, RealityRouter


class FailClosedTests(unittest.TestCase):
    def test_missing_or_invalid_bounded_resources(self):
        p = ImprovementProposal(ImprovementKind.CODE, "test", "solver", 0.2)
        for field, limit in (
            ("adaptation_wall_time_s", "max_wall_time_s"),
            ("adaptation_gpu_hours", "max_gpu_hours"),
            ("adaptation_metric_calls", "max_metric_calls"),
        ):
            budget = LearningBudget(adaptation=AdaptationBudget(**{limit: 10}))
            for value in (None, float("nan"), float("inf"), -1, True, 11):
                with self.subTest(field=field, value=value):
                    self.assertFalse(replace(p, **{field: value}).feasible(budget))
            self.assertTrue(replace(p, **{field: 10}).feasible(budget))
        budget = LearningBudget(runtime=RuntimeBudget(max_energy_mj=10))
        self.assertFalse(p.feasible(budget))
        self.assertTrue(replace(p, runtime_energy_mj=10).feasible(budget))

    def test_invalid_unbounded_cost(self):
        p = ImprovementProposal(ImprovementKind.CODE, "test", "solver", 0.2)
        for value in (float("nan"), float("inf"), -1, True):
            self.assertFalse(replace(p, adaptation_cost_usd=value).feasible(LearningBudget()))
            self.assertFalse(replace(p, latency_ms=value).feasible(LearningBudget()))

    def test_promotion_rejects_invalid_target_and_guard(self):
        base = ProbeSnapshot("p", "data", "pred", "rev", "eval", 1, {"target": 0.5, "guard": 1})
        gate = PromotionGate(
            targets=(MetricGate("target", MetricDirection.HIGHER_IS_BETTER, min_improvement=0.1, target=True),),
            guards=(MetricGate("guard", MetricDirection.HIGHER_IS_BETTER),),
        )
        for field in ("target", "guard"):
            for value in (float("nan"), float("inf"), -float("inf"), True, "1", None):
                metrics = {"target": 0.8, "guard": 1}
                metrics[field] = value
                with self.subTest(field=field, value=value):
                    self.assertEqual(gate.assess(RealityDeltaReceipt(base, replace(base, metrics=metrics))).decision, PromotionDecision.REJECT)
        self.assertTrue(gate.assess(RealityDeltaReceipt(base, replace(base, metrics={"target": 0.8, "guard": 1}))).accepted)

    def test_environment_preempts_ambiguous_semantic_failure(self):
        decision = RealityRouter().decide(ProbeDiagnosis("p", 10, semantic_failures=2, environment_gaps=1))
        self.assertEqual(decision.primary, RealityAction.RESTORE_ENVIRONMENT)
        self.assertFalse(decision.should_learn)
