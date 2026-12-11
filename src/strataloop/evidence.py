from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
from typing import Mapping, Sequence


class ChangeKind(str, Enum):
    """Layer that actually changed between two reality probes."""

    EVALUATOR = "evaluator"
    RUNTIME_CAPABILITY = "runtime_capability"
    SEMANTIC_POLICY = "semantic_policy"
    ADAPTER = "adapter"
    MODEL_WEIGHTS = "model_weights"
    ENVIRONMENT = "environment"
    DATA = "data"


class NonComparableEvidenceError(ValueError):
    """Raised when a numeric before/after delta would launder changed evidence."""


class PromotionDecision(str, Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    INCOMPARABLE = "incomparable"


class MetricDirection(str, Enum):
    HIGHER_IS_BETTER = "higher_is_better"
    LOWER_IS_BETTER = "lower_is_better"


@dataclass(frozen=True)
class ProbeSnapshot:
    """Immutable identity for one measured probe result."""

    probe_id: str
    data_sha256: str
    predictions_sha256: str
    source_revision: str
    evaluator_revision: str
    sample_count: int
    metrics: Mapping[str, float | int | None]
    artifact_digest: str | None = None
    limits: Sequence[str] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.sample_count < 1:
            raise ValueError("sample_count must be >= 1")
        if not self.data_sha256:
            raise ValueError("data_sha256 is required")
        if not self.predictions_sha256:
            raise ValueError("predictions_sha256 is required")
        if not self.evaluator_revision:
            raise ValueError("evaluator_revision is required")


@dataclass(frozen=True)
class RealityChange:
    """A concrete layer change with evidence, not an inferred causal story."""

    kind: ChangeKind
    component: str
    summary: str
    before_revision: str | None = None
    after_revision: str | None = None
    evidence: Sequence[str] = field(default_factory=tuple)


@dataclass(frozen=True)
class RealityDeltaReceipt:
    """Audit record for a before/after probe.

    Numeric metric deltas are legal only when both snapshots use the same cohort
    and the same evaluator protocol. If the evaluator changed, StrataLoop keeps
    both measurements but refuses to present their difference as capability gain.
    """

    baseline: ProbeSnapshot
    candidate: ProbeSnapshot
    changes: Sequence[RealityChange] = field(default_factory=tuple)
    notes: Sequence[str] = field(default_factory=tuple)

    @property
    def same_cohort(self) -> bool:
        return (
            self.baseline.data_sha256 == self.candidate.data_sha256
            and self.baseline.sample_count == self.candidate.sample_count
        )

    @property
    def evaluator_stable(self) -> bool:
        evaluator_change_recorded = any(
            change.kind is ChangeKind.EVALUATOR for change in self.changes
        )
        return (
            self.baseline.evaluator_revision == self.candidate.evaluator_revision
            and not evaluator_change_recorded
        )

    @property
    def comparable(self) -> bool:
        return self.same_cohort and self.evaluator_stable

    @property
    def changed_layers(self) -> tuple[ChangeKind, ...]:
        seen: list[ChangeKind] = []
        for change in self.changes:
            if change.kind not in seen:
                seen.append(change.kind)
        return tuple(seen)

    def metric_delta(self, metric: str) -> float:
        if not self.same_cohort:
            raise NonComparableEvidenceError(
                "probe cohorts differ; numeric delta would mix data changes "
                "with capability changes"
            )
        if not self.evaluator_stable:
            raise NonComparableEvidenceError(
                "evaluator protocol changed; numeric delta would launder a "
                "measurement change as capability gain"
            )

        before = self.baseline.metrics.get(metric)
        after = self.candidate.metrics.get(metric)
        if before is None or after is None:
            raise KeyError(f"metric {metric!r} is missing from one snapshot")
        if isinstance(before, bool) or isinstance(after, bool):
            raise TypeError("boolean metrics do not define a numeric delta")
        if not isinstance(before, (int, float)) or not isinstance(after, (int, float)):
            raise TypeError("metrics must be numeric")
        delta = float(after) - float(before)
        if not all(isfinite(v) for v in (before, after, delta)):
            raise ValueError("metrics and delta must be finite")
        return delta

    def evidence_for(self, kind: ChangeKind) -> tuple[str, ...]:
        return tuple(
            item
            for change in self.changes
            if change.kind is kind
            for item in change.evidence
        )

    def evidences_model_weight_change(self) -> bool:
        """Whether this receipt explicitly proves model weights changed.

        This is a provenance statement only. It does not imply that the changed
        weights improved behavior, quality, or production utility.
        """
        return any(
            change.kind is ChangeKind.MODEL_WEIGHTS
            for change in self.changes
        )

    def claims_model_improvement(self) -> bool:
        """Backward-compatible alias for explicit model-weight attribution.

        Callers must still require a comparable positive metric delta plus an
        Arena or PromotionGate decision before describing a change as improved.
        New code should prefer evidences_model_weight_change for provenance.
        """
        return self.evidences_model_weight_change()


@dataclass(frozen=True)
class MetricGate:
    """One promotion criterion over a comparable RealityDeltaReceipt.

    Target gates require a minimum improvement. Guard gates permit at most a
    bounded regression. Direction makes error/safety rates first-class instead
    of forcing callers to negate them by hand.
    """

    metric: str
    direction: MetricDirection
    min_improvement: float = 0.0
    max_regression: float = 0.0
    target: bool = False

    def normalized_benefit(self, receipt: RealityDeltaReceipt) -> float:
        delta = receipt.metric_delta(self.metric)
        return (
            delta
            if self.direction is MetricDirection.HIGHER_IS_BETTER
            else -delta
        )


@dataclass(frozen=True)
class PromotionAssessment:
    decision: PromotionDecision
    normalized_benefits: Mapping[str, float]
    reasons: Sequence[str] = field(default_factory=tuple)

    @property
    def accepted(self) -> bool:
        return self.decision is PromotionDecision.ACCEPT


@dataclass(frozen=True)
class PromotionGate:
    """Reject local wins that damage unrelated behavior.

    This gate is intentionally evaluator-agnostic: callers provide target and
    regression metrics from a stable probe protocol. A candidate cannot be
    promoted when the cohort/evaluator changed, when no target improved enough,
    or when any guard metric regressed beyond tolerance.
    """

    targets: Sequence[MetricGate]
    guards: Sequence[MetricGate] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.targets:
            raise ValueError("promotion gate requires at least one target metric")
        if any(not gate.target for gate in self.targets):
            raise ValueError("all target gates must set target=True")
        if any(gate.target for gate in self.guards):
            raise ValueError("guard gates must set target=False")

    def assess(self, receipt: RealityDeltaReceipt) -> PromotionAssessment:
        if not receipt.comparable:
            return PromotionAssessment(
                PromotionDecision.INCOMPARABLE,
                {},
                (
                    "cohort or evaluator changed; promotion cannot be inferred "
                    "from a numeric before/after delta",
                ),
            )

        benefits: dict[str, float] = {}
        reasons: list[str] = []

        for gate in (*self.targets, *self.guards):
            try:
                if not all(isfinite(v) and v >= 0 for v in (gate.min_improvement, gate.max_regression)):
                    raise ValueError("invalid gate threshold")
                benefit = gate.normalized_benefit(receipt)
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                reasons.append(f"metric {gate.metric}: invalid or missing evidence ({exc})")
                continue
            benefits[gate.metric] = benefit
            if gate.target and benefit < gate.min_improvement:
                reasons.append(
                    f"target {gate.metric} improved {benefit:+.6f}, "
                    f"below required {gate.min_improvement:+.6f}"
                )
            if not gate.target and benefit < -gate.max_regression:
                reasons.append(
                    f"guard {gate.metric} regressed {-benefit:.6f}, "
                    f"above allowed {gate.max_regression:.6f}"
                )

        return PromotionAssessment(
            PromotionDecision.REJECT if reasons else PromotionDecision.ACCEPT,
            benefits,
            tuple(reasons),
        )
