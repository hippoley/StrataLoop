from __future__ import annotations

from .habit import TemporalHabit
from .models import (
    FailureEpisode,
    ImprovementProposal,
    ImprovementKind,
    ResourceBudget,
)
from .router import LearningRouter


def main() -> None:
    budget = ResourceBudget(
        max_context_tokens=4096,
        max_latency_ms=200,
        max_ram_mb=1024,
        max_adaptation_cost_usd=2.0,
        offline_first=True,
    )

    failure = FailureEpisode(
        failure_id="home-state-017",
        failure_class="state_preservation",
        symptom="ADD was interpreted as REPLACE",
        affected_component="semantic_state_transition",
        recurrence=0.72,
        risk=0.35,
        reversibility=0.92,
        evidence_count=37,
        metadata={"utterance": "Keep living-room AC on; turn on bedroom AC too at 23C."},
    )

    route = LearningRouter().choose(failure, budget)

    candidates = [
        ImprovementProposal(
            kind=ImprovementKind.PROMPT,
            hypothesis="Make additive state-preservation explicit in the system prompt.",
            target_component="semantic_state_transition",
            expected_quality_gain=0.07,
            context_tokens=1800,
            latency_ms=15,
            adaptation_cost_usd=0.08,
            regression_risk=0.03,
        ),
        ImprovementProposal(
            kind=ImprovementKind.SKILL,
            hypothesis="Install a compact preserve-untouched-state procedure.",
            target_component="semantic_state_transition",
            expected_quality_gain=0.065,
            context_tokens=120,
            latency_ms=4,
            adaptation_cost_usd=0.17,
            regression_risk=0.01,
        ),
        ImprovementProposal(
            kind=ImprovementKind.WEIGHTS,
            hypothesis="Train state-delta behavior into the local model.",
            target_component="model_policy",
            expected_quality_gain=0.11,
            context_tokens=0,
            latency_ms=-3,
            adaptation_cost_usd=80.0,
            regression_risk=0.05,
            reversible=False,
        ),
    ]

    winner = max(candidates, key=lambda item: item.utility(budget))

    habit = TemporalHabit(
        habit_id="bedroom-evening-ventilation",
        condition="bedroom occupied, 22:30-00:30, CO2 > 900ppm",
        action="open window 15-25%",
        supporting_observations=17,
        counter_observations=2,
        accepted_probes=8,
        rejected_probes=1,
        exceptions=("rain", "outdoor PM2.5 high", "AC cooling"),
    )

    print("StrataLoop demo")
    print("---------------")
    print(f"baseline route: {route.value}")
    print("candidate utilities:")
    for candidate in candidates:
        print(f"  {candidate.kind.value:7s} {candidate.utility(budget): .3f}")
    print(f"budget-aware winner: {winner.kind.value}")
    print(f"habit confidence now: {habit.confidence():.3f}")
    print(f"habit confidence after 60d silence: {habit.confidence(60):.3f}")


if __name__ == "__main__":
    main()
