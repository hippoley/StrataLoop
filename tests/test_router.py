import unittest

from strataloop.models import FailureEpisode, ImprovementKind, ImprovementProposal, ResourceBudget
from strataloop.router import LearningRouter


class LearningRouterTests(unittest.TestCase):
    def setUp(self):
        self.router = LearningRouter()
        self.budget = ResourceBudget(max_adaptation_cost_usd=2)

    def test_one_off_failure_goes_to_memory(self):
        failure = FailureEpisode("f1", "one_off", "single unusual correction", "state", 0.05, 0.1, 1.0, evidence_count=1)
        self.assertEqual(self.router.choose(failure, self.budget), ImprovementKind.MEMORY)

    def test_repeated_reversible_procedure_goes_to_skill(self):
        failure = FailureEpisode("f2", "state_preservation", "ADD becomes REPLACE", "semantic_state_transition", 0.72, 0.3, 0.9, evidence_count=37)
        self.assertEqual(self.router.choose(failure, self.budget), ImprovementKind.SKILL)

    def test_textual_failure_goes_to_prompt(self):
        failure = FailureEpisode("f3", "format", "output shape drifts", "textual_policy", 0.55, 0.1, 1.0, evidence_count=12)
        self.assertEqual(self.router.choose(failure, self.budget), ImprovementKind.PROMPT)

    def test_weight_branch_is_reachable(self):
        failure = FailureEpisode("f4", "long_horizon", "repeated planning error", "policy", 0.95, 0.2, 0.9, requires_long_horizon_credit=True, evidence_count=800)
        budget = ResourceBudget(max_adaptation_cost_usd=50)
        self.assertEqual(self.router.choose(failure, budget), ImprovementKind.WEIGHTS)

    def test_selector_rejects_over_budget_candidate(self):
        budget = ResourceBudget(max_context_tokens=100, max_adaptation_cost_usd=1)
        expensive = ImprovementProposal(ImprovementKind.PROMPT, "big", "x", 1.0, context_tokens=200)
        feasible = ImprovementProposal(ImprovementKind.SKILL, "small", "x", 0.5, context_tokens=20)
        self.assertEqual(self.router.select((expensive, feasible), budget).kind, ImprovementKind.SKILL)


if __name__ == "__main__":
    unittest.main()
