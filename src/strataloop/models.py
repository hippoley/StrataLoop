from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Sequence


class ImprovementKind(str, Enum):
    MEMORY = "memory"
    PROMPT = "prompt"
    SKILL = "skill"
    CODE = "code"
    WEIGHTS = "weights"


class ProbeStage(str, Enum):
    OBSERVE = "observe"
    SHADOW = "shadow"
    SUGGEST = "suggest"
    REVERSIBLE_ACTION = "reversible_action"
    PROMOTE = "promote"


@dataclass(frozen=True)
class ResourceBudget:
    max_context_tokens: int = 4096
    max_latency_ms: float = 250.0
    max_ram_mb: float = 2048.0
    max_adaptation_cost_usd: float = 1.0
    offline_first: bool = True


@dataclass(frozen=True)
class FailureEpisode:
    failure_id: str
    failure_class: str
    symptom: str
    affected_component: str
    recurrence: float
    risk: float
    reversibility: float
    requires_external_knowledge: bool = False
    requires_long_horizon_credit: bool = False
    evidence_count: int = 1
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("recurrence", "risk", "reversibility"):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1]")
        if self.evidence_count < 1:
            raise ValueError("evidence_count must be >= 1")


@dataclass(frozen=True)
class ImprovementProposal:
    kind: ImprovementKind
    hypothesis: str
    target_component: str
    expected_quality_gain: float
    context_tokens: int = 0
    latency_ms: float = 0.0
    adaptation_cost_usd: float = 0.0
    regression_risk: float = 0.0
    reversible: bool = True
    details: Mapping[str, str] = field(default_factory=dict)

    def feasible(self, budget: ResourceBudget) -> bool:
        return (
            self.context_tokens <= budget.max_context_tokens
            and self.latency_ms <= budget.max_latency_ms
            and self.adaptation_cost_usd <= budget.max_adaptation_cost_usd
        )

    def utility(self, budget: ResourceBudget) -> float:
        if not self.feasible(budget):
            return float("-inf")
        token_pressure = self.context_tokens / max(budget.max_context_tokens, 1)
        latency_pressure = max(self.latency_ms, 0.0) / max(budget.max_latency_ms, 1.0)
        cost_pressure = self.adaptation_cost_usd / max(budget.max_adaptation_cost_usd, 0.01)
        rollback_bonus = 0.05 if self.reversible else -0.15
        return (
            self.expected_quality_gain
            - 0.20 * token_pressure
            - 0.15 * latency_pressure
            - 0.20 * cost_pressure
            - 0.30 * self.regression_risk
            + rollback_bonus
        )


@dataclass(frozen=True)
class ImprovementReceipt:
    failure_id: str
    proposal: ImprovementProposal
    probe_stage: ProbeStage
    before_score: float
    heldout_score: float
    regression_delta: float
    accepted: bool
    evidence: Sequence[str] = field(default_factory=tuple)

    @property
    def heldout_gain(self) -> float:
        return self.heldout_score - self.before_score
