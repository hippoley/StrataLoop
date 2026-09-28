from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from ..arena import ArenaContender
from ..evidence import (
    ChangeKind,
    ProbeSnapshot,
    RealityChange,
    RealityDeltaReceipt,
)
from ..models import ImprovementKind, ImprovementProposal


class LearnedCandidateEvidenceError(ValueError):
    """Raised when checkpoint provenance and measured evidence do not line up."""


@dataclass(frozen=True)
class LearnedCandidateManifest:
    candidate_id: str
    architecture: str
    source_revision: str
    model_sha256: str
    model_bytes: int
    probe_id: str | None
    cohort_sha256: str | None
    evaluator_revision: str | None
    probe_runtime_revision: str | None
    prediction_sha256s: tuple[str, ...]
    training_report: Mapping[str, Any] | None = None

    @classmethod
    def from_json(cls, path: str | Path) -> "LearnedCandidateManifest":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_mapping(raw)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "LearnedCandidateManifest":
        if raw.get("manifest_version") not in {
            "nluslot.learned_candidate.v1",
            "nluslot.learned_candidate.v2",
        }:
            raise LearnedCandidateEvidenceError(
                "unsupported learned-candidate manifest version"
            )
        source_revision = str(raw.get("source_revision") or "")
        model = raw.get("model") or {}
        model_sha = str(model.get("sha256") or "")
        if len(model_sha) != 64:
            raise LearnedCandidateEvidenceError("model sha256 is required")
        if not source_revision:
            raise LearnedCandidateEvidenceError("source_revision is required")

        prediction_sha256s = tuple(
            str(item.get("sha256"))
            for item in (raw.get("predictions") or [])
            if isinstance(item, Mapping) and item.get("sha256")
        )
        return cls(
            candidate_id=str(raw.get("candidate_id") or ""),
            architecture=str(raw.get("architecture") or "unknown"),
            source_revision=source_revision,
            model_sha256=model_sha,
            model_bytes=int(model.get("bytes") or 0),
            probe_id=(
                str(raw["probe_id"]) if raw.get("probe_id") is not None else None
            ),
            cohort_sha256=(
                str(raw["cohort_sha256"])
                if raw.get("cohort_sha256") is not None
                else None
            ),
            evaluator_revision=(
                str(raw["evaluator_revision"])
                if raw.get("evaluator_revision") is not None
                else None
            ),
            probe_runtime_revision=(
                str(raw["probe_runtime_revision"])
                if raw.get("probe_runtime_revision") is not None
                else None
            ),
            prediction_sha256s=prediction_sha256s,
            training_report=(
                raw.get("training_report")
                if isinstance(raw.get("training_report"), Mapping)
                else None
            ),
        )


@dataclass(frozen=True)
class LearnedPolicyMeasurement:
    """Validation evidence used for Arena selection, never final held-out proof."""

    probe_id: str
    data_sha256: str
    evaluator_revision: str
    runtime_revision: str
    predictions_sha256: str
    sample_count: int
    metric: str
    baseline_value: float
    candidate_value: float
    latency_ms: float
    runtime_ram_mb: float = 0.0
    runtime_energy_mj: float | None = None
    adaptation_cost_usd: float = 0.0
    adaptation_wall_time_s: float | None = None
    adaptation_gpu_hours: float | None = None
    requires_network: bool = False

    @property
    def gain(self) -> float:
        return self.candidate_value - self.baseline_value


def validate_measurement_binding(
    manifest: LearnedCandidateManifest,
    measurement: LearnedPolicyMeasurement,
) -> None:
    if not manifest.candidate_id:
        raise LearnedCandidateEvidenceError("candidate_id is required")
    if measurement.sample_count < 1:
        raise LearnedCandidateEvidenceError("sample_count must be >= 1")
    if manifest.probe_id is not None and manifest.probe_id != measurement.probe_id:
        raise LearnedCandidateEvidenceError(
            "manifest probe_id does not match measured selection evidence"
        )
    if (
        manifest.cohort_sha256 is not None
        and manifest.cohort_sha256 != measurement.data_sha256
    ):
        raise LearnedCandidateEvidenceError(
            "manifest cohort does not match measured selection cohort"
        )
    if (
        manifest.evaluator_revision is not None
        and manifest.evaluator_revision != measurement.evaluator_revision
    ):
        raise LearnedCandidateEvidenceError(
            "manifest evaluator revision does not match measurement"
        )
    if (
        manifest.probe_runtime_revision is not None
        and manifest.probe_runtime_revision != measurement.runtime_revision
    ):
        raise LearnedCandidateEvidenceError(
            "manifest probe runtime revision does not match measurement"
        )
    if (
        manifest.prediction_sha256s
        and measurement.predictions_sha256 not in manifest.prediction_sha256s
    ):
        raise LearnedCandidateEvidenceError(
            "measured predictions are not bound into the checkpoint manifest"
        )


def learned_policy_contender(
    manifest: LearnedCandidateManifest,
    measurement: LearnedPolicyMeasurement,
) -> ArenaContender:
    validate_measurement_binding(manifest, measurement)

    report = manifest.training_report or {}
    adaptation_seconds = measurement.adaptation_wall_time_s
    if adaptation_seconds is None and isinstance(report.get("seconds"), (int, float)):
        adaptation_seconds = float(report["seconds"])

    proposal = ImprovementProposal(
        kind=ImprovementKind.WEIGHTS,
        hypothesis=(
            f"learned checkpoint {manifest.candidate_id} improves "
            f"{measurement.metric} on validation cohort {measurement.probe_id}"
        ),
        target_component="semantic_policy",
        expected_quality_gain=measurement.gain,
        latency_ms=measurement.latency_ms,
        runtime_ram_mb=measurement.runtime_ram_mb,
        runtime_energy_mj=measurement.runtime_energy_mj,
        requires_network=measurement.requires_network,
        adaptation_cost_usd=measurement.adaptation_cost_usd,
        adaptation_wall_time_s=adaptation_seconds,
        adaptation_gpu_hours=measurement.adaptation_gpu_hours,
        regression_risk=0.0,
        reversible=True,
        details={
            "candidate_id": manifest.candidate_id,
            "architecture": manifest.architecture,
            "model_sha256": manifest.model_sha256,
            "model_bytes": str(manifest.model_bytes),
            "training_source_revision": manifest.source_revision,
            "probe_runtime_revision": measurement.runtime_revision,
            "probe_id": measurement.probe_id,
            "selection_metric": measurement.metric,
            "predictions_sha256": measurement.predictions_sha256,
            "evaluator_revision": measurement.evaluator_revision,
        },
    )
    return ArenaContender(
        contender_id=f"weights:{manifest.candidate_id}",
        provider=f"nluslot.{manifest.architecture}",
        proposal=proposal,
        selection_split="validation",
        artifact=manifest,
    )


def model_weight_reality_receipt(
    baseline: ProbeSnapshot,
    candidate: ProbeSnapshot,
    manifest: LearnedCandidateManifest,
) -> RealityDeltaReceipt:
    expected_runtime_revision = manifest.probe_runtime_revision
    if expected_runtime_revision is None:
        raise LearnedCandidateEvidenceError(
            "model-weight claims require a probe_runtime_revision-bound manifest"
        )
    if baseline.source_revision != candidate.source_revision:
        raise LearnedCandidateEvidenceError(
            "runtime revision changed between baseline and candidate; "
            "cannot attribute the delta to model weights alone"
        )
    if candidate.source_revision != expected_runtime_revision:
        raise LearnedCandidateEvidenceError(
            "candidate snapshot runtime revision does not match checkpoint manifest"
        )
    if (
        manifest.prediction_sha256s
        and candidate.predictions_sha256 not in manifest.prediction_sha256s
    ):
        raise LearnedCandidateEvidenceError(
            "candidate snapshot predictions are not bound into manifest"
        )

    return RealityDeltaReceipt(
        baseline=baseline,
        candidate=candidate,
        changes=(
            RealityChange(
                kind=ChangeKind.MODEL_WEIGHTS,
                component=manifest.architecture,
                summary=(
                    f"checkpoint changed to {manifest.candidate_id} "
                    f"({manifest.model_sha256[:12]})"
                ),
                before_revision=None,
                after_revision=manifest.model_sha256,
                evidence=(
                    f"model_sha256={manifest.model_sha256}",
                    f"candidate_id={manifest.candidate_id}",
                    f"training_source_revision={manifest.source_revision}",
                    f"probe_runtime_revision={expected_runtime_revision}",
                ),
            ),
        ),
        notes=(
            "model improvement may be claimed only if cohort/evaluator remain "
            "comparable and promotion guards pass",
        ),
    )
