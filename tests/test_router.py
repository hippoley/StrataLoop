import unittest

from strataloop.models import FailureEpisode, ImprovementKind, ResourceBudget
from strataloop.router import LearningRouter


class LearningRouterTests(unittest.TestCase):
    def setUp(self):
        self.router = LearningRouter()
        self.budget = ResourceBudget(max_adaptation_cost_usd=2)

    def test_one_off_failure_goes_to_memory(self):
        failure = FailureEpisode(
            failure_id="f1",
            failure_class="one_off",
            symptom="single unusual correction",
            affected_component="state",
            recurrence=0.05,
            risk=0.1,
            reversibility=1.0,
            evidence_count=1,
        )
        self.assertEqual(self.router.choose(failure, self.budget), ImprovementKind.MEMORY)

    def test_repeated_reversible_procedure_goes_to_skill(self):
        failure = FailureEpisode(
            failure_id="f2",
            failure_class="state_preservation",
            symptom="ADD becomes REPLACE",
            affected_component="semantic_state_transition",
            recurrence=0.72,
            risk=0.3,
            reversibility=0.9,
            evidence_count=37,
        )
        self.assertEqual(self.router.choose(failure, self.budget), ImprovementKind.SKILL)

    def test_textual_failure_goes_to_prompt(self):
        failure = FailureEpisode(
            failure_id="f3",
            failure_class="format",
            symptom="output shape drifts",
            affected_component="textual_policy",
            recurrence=0.55,
            risk=0.1,
            reversibility=1.0,
            evidence_count=12,
        )
        self.assertEqual(self.router.choose(failure, self.budget), ImprovementKind.PROMPT)


if __name__ == "__main__":
    unittest.main()
