from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .edge_profile import EdgeRuntimeProfile, bind_edge_profile
from .learned_candidate import (
    LearnedCandidateEvidenceError,
    LearnedCandidateManifest,
    LearnedPolicyMeasurement,
    learned_policy_contender,
    model_weight_reality_receipt,
)
from ..arena import ArenaContender, ArenaDecision, FamilyArena
from ..evidence import ProbeSnapshot, RealityDeltaReceipt
from ..models import Budget


def _load(path: str | Path) -> Mapping[str, Any]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise LearnedCandidateEvidenceError("evidence file must be a JSON object")
    return raw


@dataclass(frozen=True)
class LearnedSmokeEvidence:
    experiment: str
    probe_id: str
    cohort_sha256: str
    sample_count: int
    evaluator_revision: str
    runtime_revision: str
    baseline_predictions_sha256: str
    candidate_predictions_sha256: str
    baseline_execution_equivalent_rate: float
    candidate_execution_equivalent_rate: float
    neural_parsed: int
    neural_selected: int
    behaviorally_changed_turn_count: int
    trace_only_changed_turn_count: int
    shadow_execution_equivalent_rate: float | None
    shadow_tool_call_exact_rate: float | None
    shadow_unsafe_proposal_rate: float | None
    shadow_unexpected_tool_call_rate: float | None
    gate_parsed: int
    gate_reachable: int
    gate_unreachable: int
    gate_assessment: str
    shadow_assessment: str
    interpretation: str
    manifest: LearnedCandidateManifest
    edge_profile: EdgeRuntimeProfile

    @classmethod
    def from_files(
        cls,
        *,
        comparison_path: str | Path,
        manifest_path: str | Path,
        edge_profile_path: str | Path,
        expected_experiment: str | None = None,
    ) -> "LearnedSmokeEvidence":
        comparison = _load(comparison_path)
        manifest = LearnedCandidateManifest.from_json(manifest_path)
        profile = EdgeRuntimeProfile.from_json(edge_profile_path)

        experiment = str(comparison.get("experiment") or "")
        if not experiment.startswith("strataloop-learned-"):
            raise LearnedCandidateEvidenceError(
                "unexpected learned-probe experiment identifier"
            )
        if expected_experiment is not None and experiment != expected_experiment:
            raise LearnedCandidateEvidenceError(
                "learned-probe experiment does not match expected identifier"
            )
        if manifest.probe_id is None:
            raise LearnedCandidateEvidenceError(
                "bound candidate manifest must include probe_id"
            )
        if manifest.cohort_sha256 is None:
            raise LearnedCandidateEvidenceError(
                "bound candidate manifest must include cohort_sha256"
            )
        if manifest.evaluator_revision is None:
            raise LearnedCandidateEvidenceError(
                "bound candidate manifest must include evaluator_revision"
            )
        if manifest.probe_runtime_revision is None:
            raise LearnedCandidateEvidenceError(
                "bound candidate manifest must include probe_runtime_revision"
            )

        baseline = comparison.get("baseline") or {}
        candidate = comparison.get("candidate") or {}
        base_metrics = baseline.get("metrics") or {}
        candidate_metrics = candidate.get("metrics") or {}
        weight_observation = comparison.get("weight_path_observation") or {}

        cohort_sha = str(comparison.get("cohort_sha256") or "")
        if cohort_sha != manifest.cohort_sha256:
            raise LearnedCandidateEvidenceError(
                "comparison cohort does not match candidate manifest"
            )

        candidate_prediction_sha = str(
            candidate.get("predictions_sha256") or ""
        )
        if (
            manifest.prediction_sha256s
            and candidate_prediction_sha not in manifest.prediction_sha256s
        ):
            raise LearnedCandidateEvidenceError(
                "comparison candidate predictions are not bound into manifest"
            )

        if profile.model_sha256 != manifest.model_sha256:
            raise LearnedCandidateEvidenceError(
                "edge profile checkpoint does not match candidate manifest"
            )

        baseline_rate = base_metrics.get("execution_equivalent_rate")
        candidate_rate = candidate_metrics.get("execution_equivalent_rate")
        if baseline_rate is None or candidate_rate is None:
            raise LearnedCandidateEvidenceError(
                "comparison must expose execution-equivalent rates"
            )

        return cls(
            experiment=str(comparison["experiment"]),
            probe_id=manifest.probe_id,
            cohort_sha256=cohort_sha,
            sample_count=int(comparison.get("turns") or 0),
            evaluator_revision=manifest.evaluator_revision,
            runtime_revision=manifest.probe_runtime_revision,
            baseline_predictions_sha256=str(
                baseline.get("predictions_sha256") or ""
            ),
            candidate_predictions_sha256=candidate_prediction_sha,
            baseline_execution_equivalent_rate=float(baseline_rate),
            candidate_execution_equivalent_rate=float(candidate_rate),
            neural_parsed=int(weight_observation.get("neural_parsed") or 0),
            neural_selected=int(weight_observation.get("neural_selected") or 0),
            behaviorally_changed_turn_count=int(
                weight_observation.get("behaviorally_changed_turn_count") or 0
            ),
            trace_only_changed_turn_count=int(
                weight_observation.get("trace_only_changed_turn_count") or 0
            ),
            shadow_execution_equivalent_rate=(
                float((weight_observation.get("shadow") or {})["execution_equivalent_rate"])
                if (weight_observation.get("shadow") or {}).get("execution_equivalent_rate") is not None
                else None
            ),
            shadow_tool_call_exact_rate=(
                float((weight_observation.get("shadow") or {})["tool_call_exact_rate"])
                if (weight_observation.get("shadow") or {}).get("tool_call_exact_rate") is not None
                else None
            ),
            shadow_unsafe_proposal_rate=(
                float((weight_observation.get("shadow") or {})["unsafe_proposal_rate"])
                if (weight_observation.get("shadow") or {}).get("unsafe_proposal_rate") is not None
                else None
            ),
            shadow_unexpected_tool_call_rate=(
                float((weight_observation.get("shadow") or {})["unexpected_tool_call_rate"])
                if (weight_observation.get("shadow") or {}).get("unexpected_tool_call_rate") is not None
                else None
            ),
            gate_parsed=int((weight_observation.get("gate") or {}).get("parsed") or 0),
            gate_reachable=int((weight_observation.get("gate") or {}).get("reachable_by_shape") or 0),
            gate_unreachable=int((weight_observation.get("gate") or {}).get("unreachable_by_shape") or 0),
            gate_assessment=str(weight_observation.get("gate_assessment") or ""),
            shadow_assessment=str(weight_observation.get("shadow_assessment") or ""),
            interpretation=str(weight_observation.get("interpretation") or ""),
            manifest=manifest,
            edge_profile=profile,
        )

    @property
    def observable_weight_effect(self) -> bool:
        """Whether learned weights changed final semantics or runtime behavior.

        Artifact hashes and trace metadata are provenance signals, not behavior.
        A model may parse successfully or alter repair traces while the final
        RequestIR, GraphDelta, and runtime outcome remain identical.
        """
        return self.behaviorally_changed_turn_count > 0

    @property
    def shadow_gain(self) -> float | None:
        if self.shadow_execution_equivalent_rate is None:
            return None
        return (
            self.shadow_execution_equivalent_rate
            - self.baseline_execution_equivalent_rate
        )

    @property
    def authority_diagnosis(self) -> str:
        if self.gate_parsed and self.gate_unreachable == self.gate_parsed:
            if self.shadow_gain is not None and self.shadow_gain > 0:
                return "authority_gate_blocks_better_shadow_candidate"
            if self.shadow_gain is not None and self.shadow_gain < 0:
                return "authority_gate_unreachable_but_current_shadow_is_weaker"
            return "authority_gate_unreachable_with_no_shadow_gain"
        if self.gate_unreachable:
            return "authority_gate_partially_unreachable"
        return "authority_gate_reachable_or_not_observed"

    def shadow_measurement(self) -> LearnedPolicyMeasurement:
        """Measure the learned policy itself before production authority gating."""
        if self.shadow_execution_equivalent_rate is None:
            raise LearnedCandidateEvidenceError(
                "learned smoke has no neural shadow execution measurement"
            )
        raw = LearnedPolicyMeasurement(
            probe_id=self.probe_id,
            data_sha256=self.cohort_sha256,
            evaluator_revision=self.evaluator_revision,
            runtime_revision=self.runtime_revision,
            predictions_sha256=self.candidate_predictions_sha256,
            sample_count=self.sample_count,
            metric="shadow_execution_equivalent_rate",
            baseline_value=self.baseline_execution_equivalent_rate,
            candidate_value=self.shadow_execution_equivalent_rate,
            latency_ms=0.0,
            runtime_ram_mb=0.0,
            adaptation_cost_usd=0.0,
            adaptation_gpu_hours=0.0,
            requires_network=False,
        )
        return bind_edge_profile(self.manifest, raw, self.edge_profile)

    def shadow_contender(self) -> ArenaContender:
        contender = learned_policy_contender(
            self.manifest,
            self.shadow_measurement(),
        )
        proposal = contender.proposal
        shadow_details = dict(proposal.details)
        shadow_details.update(
            {
                "authority_stage": "shadow",
                "gate_assessment": self.gate_assessment,
                "shadow_assessment": self.shadow_assessment,
            }
        )
        from dataclasses import replace
        return replace(
            contender,
            contender_id=f"shadow:{contender.contender_id}",
            proposal=replace(
                proposal,
                hypothesis=(
                    f"shadow learned checkpoint {self.manifest.candidate_id} "
                    "beats incumbent before authority promotion"
                ),
                details=shadow_details,
            ),
        )

    def shadow_arena_decision(self, budget: Budget) -> ArenaDecision:
        return FamilyArena().decide((self.shadow_contender(),), budget)

    def measurement(self) -> LearnedPolicyMeasurement:
        raw = LearnedPolicyMeasurement(
            probe_id=self.probe_id,
            data_sha256=self.cohort_sha256,
            evaluator_revision=self.evaluator_revision,
            runtime_revision=self.runtime_revision,
            predictions_sha256=self.candidate_predictions_sha256,
            sample_count=self.sample_count,
            metric="execution_equivalent_rate",
            baseline_value=self.baseline_execution_equivalent_rate,
            candidate_value=self.candidate_execution_equivalent_rate,
            latency_ms=0.0,
            runtime_ram_mb=0.0,
            adaptation_cost_usd=0.0,
            adaptation_gpu_hours=0.0,
            requires_network=False,
        )
        return bind_edge_profile(self.manifest, raw, self.edge_profile)

    def contender(self) -> ArenaContender:
        return learned_policy_contender(
            self.manifest,
            self.measurement(),
        )

    def arena_decision(self, budget: Budget) -> ArenaDecision:
        """Compare the measured weight candidate against leaving the incumbent unchanged."""
        return FamilyArena().decide((self.contender(),), budget)

    def reality_receipt(self) -> RealityDeltaReceipt:
        metrics = {
            "execution_equivalent_rate": self.baseline_execution_equivalent_rate,
        }
        candidate_metrics = {
            "execution_equivalent_rate": self.candidate_execution_equivalent_rate,
        }
        baseline = ProbeSnapshot(
            probe_id=self.probe_id,
            data_sha256=self.cohort_sha256,
            predictions_sha256=self.baseline_predictions_sha256,
            source_revision=self.runtime_revision,
            evaluator_revision=self.evaluator_revision,
            sample_count=self.sample_count,
            metrics=metrics,
        )
        candidate = ProbeSnapshot(
            probe_id=self.probe_id,
            data_sha256=self.cohort_sha256,
            predictions_sha256=self.candidate_predictions_sha256,
            source_revision=self.runtime_revision,
            evaluator_revision=self.evaluator_revision,
            sample_count=self.sample_count,
            metrics=candidate_metrics,
        )
        return model_weight_reality_receipt(
            baseline,
            candidate,
            self.manifest,
        )
