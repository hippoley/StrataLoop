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
from .reality_router import (
    ProbeDiagnosis,
    RealityAction,
    RealityDecision,
    RealityRouter,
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
    "ProbeDiagnosis",
    "ProbeSnapshot",
    "ProbeStage",
    "RealityAction",
    "RealityChange",
    "RealityDecision",
    "RealityRouter",
    "RealityDeltaReceipt",
    "ResourceBudget",
    "RuntimeBudget",
    "LearningRouter",
]
