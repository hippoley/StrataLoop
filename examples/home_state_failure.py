from strataloop.models import FailureEpisode, ResourceBudget
from strataloop.router import LearningRouter

failure = FailureEpisode(
    failure_id="state-001",
    failure_class="state_preservation",
    symptom="Bedroom ADD removed living-room AC state",
    affected_component="semantic_state_transition",
    recurrence=0.72,
    risk=0.35,
    reversibility=0.92,
    evidence_count=37,
)

budget = ResourceBudget(max_context_tokens=4096, max_latency_ms=200, max_adaptation_cost_usd=2)
print(LearningRouter().choose(failure, budget).value)
