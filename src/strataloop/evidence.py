from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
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
        return float(after) - float(before)

    def evidence_for(self, kind: ChangeKind) -> tuple[str, ...]:
        return tuple(
            item
            for change in self.changes
            if change.kind is kind
            for item in change.evidence
        )

    def claims_model_improvement(self) -> bool:
        """True only when model-weight change is explicitly evidenced.

        Better output after evaluator/runtime/adapter changes is deliberately not
        enough to infer model improvement.
        """
        return any(
            change.kind is ChangeKind.MODEL_WEIGHTS
            for change in self.changes
        )
