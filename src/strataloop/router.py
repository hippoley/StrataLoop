from __future__ import annotations

from .models import FailureEpisode, ImprovementKind, ResourceBudget


class LearningRouter:
    """Transparent baseline router.

    This is intentionally a rule baseline, not an LLM pretending to be a
    meta-learner. The project should earn the right to replace these rules with
    a learned policy only after enough real improvement decisions exist.
    """

    def choose(self, failure: FailureEpisode, budget: ResourceBudget) -> ImprovementKind:
        if failure.requires_external_knowledge:
            return ImprovementKind.MEMORY

        if failure.requires_long_horizon_credit and failure.evidence_count >= 500:
            if budget.max_adaptation_cost_usd >= 25:
                return ImprovementKind.WEIGHTS

        if failure.risk >= 0.8:
            return ImprovementKind.CODE

        if failure.recurrence < 0.2 or failure.evidence_count < 3:
            return ImprovementKind.MEMORY

        if failure.affected_component in {"instruction", "format", "textual_policy"}:
            return ImprovementKind.PROMPT

        if failure.reversibility >= 0.7 and failure.recurrence >= 0.4:
            return ImprovementKind.SKILL

        if failure.recurrence >= 0.75 and failure.evidence_count >= 100:
            if budget.max_adaptation_cost_usd >= 5:
                return ImprovementKind.WEIGHTS

        return ImprovementKind.CODE
