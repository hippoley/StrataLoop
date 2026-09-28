from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .reality_router import ProbeDiagnosis


@dataclass(frozen=True)
class BenchmarkHeadroomAudit:
    probe_id: str
    sample_count: int
    home_count: int
    scenario_count: int
    actionable_agent_defects: int
    benchmark_adjudication_required: int
    environment_or_runtime_gaps: int
    speech_evidence_sha256: str | None = None
    semantic_cohort_sha256: str | None = None

    @classmethod
    def from_probe_report(
        cls,
        report: Mapping[str, Any],
        *,
        home_count: int,
    ) -> "BenchmarkHeadroomAudit":
        attribution = report.get("reality_attribution_counts") or {}
        runtime = report.get("runtime") or {}
        runtime_evidence = report.get("runtime_evidence") or {}
        return cls(
            probe_id=str(report.get("probe") or ""),
            sample_count=int(report.get("turns") or 0),
            home_count=int(home_count),
            scenario_count=int(report.get("scenario_count") or 0),
            actionable_agent_defects=int(
                report.get("actionable_agent_defects") or 0
            ),
            benchmark_adjudication_required=int(
                attribution.get("benchmark_adjudication_required") or 0
            ),
            environment_or_runtime_gaps=int(
                runtime.get("execution_unavailable") or 0
            ),
            speech_evidence_sha256=(
                str(runtime_evidence.get("speech_evidence_sha256"))
                if runtime_evidence.get("speech_evidence_sha256")
                else None
            ),
            semantic_cohort_sha256=(
                str(report.get("turns_sha256"))
                if report.get("turns_sha256")
                else None
            ),
        )

    @property
    def incumbent_is_actionably_saturated(self) -> bool:
        return (
            self.sample_count > 0
            and self.scenario_count > 0
            and self.actionable_agent_defects == 0
        )

    def diagnosis(self) -> ProbeDiagnosis:
        return ProbeDiagnosis(
            probe_id=self.probe_id or "benchmark-headroom-audit",
            sample_count=self.sample_count,
            home_count=self.home_count,
            semantic_failures=self.actionable_agent_defects,
            benchmark_headroom_gaps=int(
                self.incumbent_is_actionably_saturated
            ),
            environment_gaps=self.environment_or_runtime_gaps,
            notes=(
                (
                    "incumbent has zero actionable agent defects on current "
                    "probe; collect new reality failures before funding learning"
                )
                if self.incumbent_is_actionably_saturated
                else (
                    f"{self.actionable_agent_defects} actionable agent defect(s) "
                    "remain and can support a learning probe"
                )
            ,),
        )
