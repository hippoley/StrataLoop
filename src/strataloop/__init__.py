"""StrataLoop: a learning control plane for resource-constrained agents."""

from .benchmark_headroom import BenchmarkHeadroomAudit
from .arena import ArenaContender, ArenaOutcome, ArenaSelection, FamilyArena
from .family_arena import (
    CrossFamilyShadowArena,
    ShadowFamilyRanking,
    ShadowFamilyResult,
)
from .evidence import (
    ChangeKind,
    MetricDirection,
    MetricGate,
    NonComparableEvidenceError,
    ProbeSnapshot,
    PromotionAssessment,
    PromotionDecision,
    PromotionGate,
    RealityChange,
    RealityDeltaReceipt,
)
from .learning_curve import (
    LearningCurveAssessment,
    LearningCurvePoint,
    LearningFamilyBudgetGate,
    LearningFamilyDecision,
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
    "BenchmarkHeadroomAudit",
    "ChangeKind",
    "ShadowFamilyResult",
    "ShadowFamilyRanking",
    "CrossFamilyShadowArena",
    "ArenaContender",
    "ArenaOutcome",
    "ArenaSelection",
    "FailureEpisode",
    "FamilyArena",
    "ImprovementKind",
    "ImprovementProposal",
    "ImprovementReceipt",
    "MetricDirection",
    "MetricGate",
    "NonComparableEvidenceError",
    "LearningBudget",
    "LearningFamilyDecision",
    "LearningFamilyBudgetGate",
    "LearningCurvePoint",
    "LearningCurveAssessment",
    "ProbeDiagnosis",
    "ProbeSnapshot",
    "ProbeStage",
    "PromotionAssessment",
    "PromotionDecision",
    "PromotionGate",
    "RealityAction",
    "RealityChange",
    "RealityDecision",
    "RealityRouter",
    "RealityDeltaReceipt",
    "ResourceBudget",
    "RuntimeBudget",
    "LearningRouter",
]
