from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from .models import Budget, ImprovementProposal, ImprovementReceipt
from .router import LearningRouter


_ALLOWED_SELECTION_SPLITS = {"adapt", "validation", "adapt_validation"}


@dataclass(frozen=True)
class ArenaContender:
    """Provider-neutral candidate entering the learning-mechanism arena.

    `selection_split` is deliberately explicit. Held-out evidence is forbidden
    here so a provider cannot win by leaking the final test set into selection.
    """

    contender_id: str
    provider: str
    proposal: ImprovementProposal
    selection_split: str
    artifact: Any = None

    def __post_init__(self) -> None:
        if self.selection_split not in _ALLOWED_SELECTION_SPLITS:
            raise ValueError(
                "selection_split must be adaptation/validation evidence; "
                "held-out evidence is reserved for post-selection receipts"
            )


@dataclass(frozen=True)
class ArenaSelection:
    winner: ArenaContender
    ranked: tuple[ArenaContender, ...]
    rejected_infeasible: tuple[ArenaContender, ...]


@dataclass(frozen=True)
class ArenaOutcome:
    selection: ArenaSelection
    receipt: ImprovementReceipt


class FamilyArena:
    """Fair competition layer across independent improvement providers.

    The arena never asks *how* an optimizer produced its artifact. GEPA, a
    hand-written skill, DGM, ART, or a future provider all submit the same
    ImprovementProposal contract. Selection can use adaptation/validation
    evidence only. Held-out evidence enters only after a winner is frozen.
    """

    def __init__(self, router: LearningRouter | None = None) -> None:
        self.router = router or LearningRouter()

    def select(
        self,
        contenders: Iterable[ArenaContender],
        budget: Budget,
    ) -> ArenaSelection:
        contenders = tuple(contenders)
        if not contenders:
            raise ValueError("arena requires at least one contender")

        feasible = tuple(c for c in contenders if c.proposal.feasible(budget))
        rejected = tuple(c for c in contenders if not c.proposal.feasible(budget))
        if not feasible:
            raise ValueError("arena has no feasible contenders")

        winner_proposal = self.router.select(
            (c.proposal for c in feasible),
            budget,
        )
        winner = next(c for c in feasible if c.proposal is winner_proposal)
        ranked = tuple(
            sorted(
                feasible,
                key=lambda c: c.proposal.utility(budget),
                reverse=True,
            )
        )
        return ArenaSelection(winner, ranked, rejected)

    def finalize(
        self,
        selection: ArenaSelection,
        receipt: ImprovementReceipt,
    ) -> ArenaOutcome:
        if receipt.proposal != selection.winner.proposal:
            raise ValueError(
                "held-out receipt must evaluate the frozen arena winner"
            )
        return ArenaOutcome(selection, receipt)
