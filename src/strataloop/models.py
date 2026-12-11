from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
from typing import Mapping, Sequence


def _valid_resource(value: object) -> bool:
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) and value >= 0
    except OverflowError:
        return False


def _bounded_resource(value: float | int | None, limit: float | int | None) -> bool:
    if limit is not None and not _valid_resource(limit):
        return False
    if value is None:
        return limit is None
    return _valid_resource(value) and (limit is None or value <= limit)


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
class RuntimeBudget:
    """Resources paid on every live inference after an improvement is installed."""

    max_context_tokens: int = 4096
    max_latency_ms: float = 250.0
    max_ram_mb: float = 2048.0
    max_energy_mj: float | None = None
    offline_first: bool = True


@dataclass(frozen=True)
class AdaptationBudget:
    """Resources paid while searching/training for an improvement."""

    max_cost_usd: float = 1.0
    max_metric_calls: int | None = None
    max_wall_time_s: float | None = None
    max_gpu_hours: float | None = None


@dataclass(frozen=True)
class LearningBudget:
    runtime: RuntimeBudget = field(default_factory=RuntimeBudget)
    adaptation: AdaptationBudget = field(default_factory=AdaptationBudget)


@dataclass(frozen=True)
class ResourceBudget:
    """Backward-compatible v0.x budget.

    New code should use LearningBudget so one-time adaptation cost is never
    confused with per-inference runtime cost.
    """

    max_context_tokens: int = 4096
    max_latency_ms: float = 250.0
    max_ram_mb: float = 2048.0
    max_adaptation_cost_usd: float = 1.0
    offline_first: bool = True

    def split(self) -> LearningBudget:
        return LearningBudget(
            runtime=RuntimeBudget(
                max_context_tokens=self.max_context_tokens,
                max_latency_ms=self.max_latency_ms,
                max_ram_mb=self.max_ram_mb,
                offline_first=self.offline_first,
            ),
            adaptation=AdaptationBudget(
                max_cost_usd=self.max_adaptation_cost_usd,
            ),
        )


Budget = LearningBudget | ResourceBudget


def split_budget(budget: Budget) -> LearningBudget:
    return budget if isinstance(budget, LearningBudget) else budget.split()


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

    # Runtime cost: paid after promotion on every live inference.
    context_tokens: int = 0
    latency_ms: float = 0.0
    runtime_ram_mb: float = 0.0
    runtime_energy_mj: float | None = None
    requires_network: bool = False

    # Adaptation cost: paid while searching/training for this candidate.
    adaptation_cost_usd: float = 0.0
    adaptation_metric_calls: int | None = None
    adaptation_wall_time_s: float | None = None
    adaptation_gpu_hours: float | None = None

    regression_risk: float = 0.0
    reversible: bool = True
    details: Mapping[str, str] = field(default_factory=dict)

    def runtime_feasible(self, budget: Budget) -> bool:
        b = split_budget(budget).runtime
        if not all(_valid_resource(v) for v in (self.context_tokens, self.latency_ms, self.runtime_ram_mb, b.max_context_tokens, b.max_latency_ms, b.max_ram_mb)):
            return False
        if not _bounded_resource(self.runtime_energy_mj, b.max_energy_mj):
            return False
        if self.context_tokens > b.max_context_tokens:
            return False
        if self.latency_ms > b.max_latency_ms:
            return False
        if self.runtime_ram_mb > b.max_ram_mb:
            return False
        if (
            b.max_energy_mj is not None
            and self.runtime_energy_mj is not None
            and self.runtime_energy_mj > b.max_energy_mj
        ):
            return False
        if b.offline_first and self.requires_network:
            return False
        return True

    def adaptation_feasible(self, budget: Budget) -> bool:
        b = split_budget(budget).adaptation
        if not _bounded_resource(self.adaptation_cost_usd, b.max_cost_usd):
            return False
        if not all(_bounded_resource(value, limit) for value, limit in (
            (self.adaptation_metric_calls, b.max_metric_calls),
            (self.adaptation_wall_time_s, b.max_wall_time_s),
            (self.adaptation_gpu_hours, b.max_gpu_hours),
        )):
            return False
        if self.adaptation_cost_usd > b.max_cost_usd:
            return False
        if (
            b.max_metric_calls is not None
            and self.adaptation_metric_calls is not None
            and self.adaptation_metric_calls > b.max_metric_calls
        ):
            return False
        if (
            b.max_wall_time_s is not None
            and self.adaptation_wall_time_s is not None
            and self.adaptation_wall_time_s > b.max_wall_time_s
        ):
            return False
        if (
            b.max_gpu_hours is not None
            and self.adaptation_gpu_hours is not None
            and self.adaptation_gpu_hours > b.max_gpu_hours
        ):
            return False
        return True

    def feasible(self, budget: Budget) -> bool:
        return self.runtime_feasible(budget) and self.adaptation_feasible(budget)

    def utility(self, budget: Budget) -> float:
        if not self.feasible(budget):
            return float("-inf")

        b = split_budget(budget)
        token_pressure = self.context_tokens / max(b.runtime.max_context_tokens, 1)
        latency_pressure = max(self.latency_ms, 0.0) / max(b.runtime.max_latency_ms, 1.0)
        ram_pressure = self.runtime_ram_mb / max(b.runtime.max_ram_mb, 1.0)
        cost_pressure = self.adaptation_cost_usd / max(b.adaptation.max_cost_usd, 0.01)

        metric_pressure = 0.0
        if (
            b.adaptation.max_metric_calls is not None
            and self.adaptation_metric_calls is not None
        ):
            metric_pressure = self.adaptation_metric_calls / max(
                b.adaptation.max_metric_calls, 1
            )

        rollback_bonus = 0.05 if self.reversible else -0.15
        return (
            self.expected_quality_gain
            - 0.16 * token_pressure
            - 0.12 * latency_pressure
            - 0.08 * ram_pressure
            - 0.16 * cost_pressure
            - 0.08 * metric_pressure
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
