from __future__ import annotations

from collections.abc import Iterable

from .models import FailureEpisode, ImprovementKind, ImprovementProposal, ResourceBudget


class LearningRouter:
    """Transparent baseline router plus evidence-based proposal selection.

    ``choose`` is a pre-evaluation heuristic. ``select`` is the preferred path
    once real candidate measurements exist: it compares feasible proposals
    under the same resource budget and chooses the highest measured utility.
    """

    def choose(self, failure: FailureEpisode, budget: ResourceBudget) -> ImprovementKind:
        if failure.requires_external_knowledge:
            return ImprovementKind.MEMORY

        if failure.requires_long_horizon_credit and failure.evidence_count >= 500:
            if budget.max_adaptation_cost_usd >= 25:
                return ImprovementKind.WEIGHTS

        if failure.risk >= 0.8:
            return ImprovementKind.CODE

        if failure.recurrence >= 0.75 and failure.evidence_count >= 100:
            if budget.max_adaptation_cost_usd >= 5:
                return ImprovementKind.WEIGHTS

        if failure.recurrence < 0.2 or failure.evidence_count < 3:
            return ImprovementKind.MEMORY

        if failure.affected_component in {"instruction", "format", "textual_policy"}:
            return ImprovementKind.PROMPT

        if failure.reversibility >= 0.7 and failure.recurrence >= 0.4:
            return ImprovementKind.SKILL

        return ImprovementKind.CODE

    def select(
        self,
        proposals: Iterable[ImprovementProposal],
        budget: ResourceBudget,
    ) -> ImprovementProposal:
        feasible = [proposal for proposal in proposals if proposal.feasible(budget)]
        if not feasible:
            raise ValueError("no feasible improvement proposal for the current budget")
        return max(feasible, key=lambda proposal: proposal.utility(budget))
