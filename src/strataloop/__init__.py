"""StrataLoop: a learning control plane for resource-constrained agents."""

from .arena import ArenaContender, ArenaOutcome, ArenaSelection, FamilyArena
from .evidence import (
    ChangeKind,
    NonComparableEvidenceError,
    ProbeSnapshot,
    RealityChange,
    RealityDeltaReceipt,
)
from .models import (
    AdaptationBudget,
    FailureEpisode,
    ImprovementKind,
    ImprovementProposal,
    ImprovementReceipt,
    LearningBudget,
    ProbeStage,
    ResourceBudget,
    RuntimeBudget,
)
from .router import LearningRouter

__all__ = [
    "AdaptationBudget",
    "ChangeKind",
    "ArenaContender",
    "ArenaOutcome",
    "ArenaSelection",
    "FailureEpisode",
    "FamilyArena",
    "ImprovementKind",
    "ImprovementProposal",
    "ImprovementReceipt",
    "NonComparableEvidenceError",
    "LearningBudget",
    "ProbeSnapshot",
    "ProbeStage",
    "RealityChange",
    "RealityDeltaReceipt",
    "ResourceBudget",
    "RuntimeBudget",
    "LearningRouter",
]
