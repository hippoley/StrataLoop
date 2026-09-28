from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .reality_router import ProbeDiagnosis


@dataclass(frozen=True)
class StreamingSignalAudit:
    probe_id: str
    hypothesis_rows: int
    turns: int
    home_count: int
    early_safe_commit_turns: int
    final_only_turns: int
    final_only_accuracy: float
    premature_commit_rate: float
    missed_commit_rate: float

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "StreamingSignalAudit":
        baseline = raw.get("final_only_baseline") or {}
        return cls(
            probe_id=str(raw["probe_id"]),
            hypothesis_rows=int(raw["hypothesis_rows"]),
            turns=int(raw["turns"]),
            home_count=int(raw.get("home_count") or 1),
            early_safe_commit_turns=int(raw["early_safe_commit_turns"]),
            final_only_turns=int(raw["final_only_turns"]),
            final_only_accuracy=float(baseline["commit_policy_accuracy"]),
            premature_commit_rate=float(baseline["premature_commit_rate"]),
            missed_commit_rate=float(baseline["missed_commit_rate"]),
        )

    @property
    def trivial_policy_saturates(self) -> bool:
        return (
            self.turns > 0
            and self.early_safe_commit_turns == 0
            and self.final_only_turns == self.turns
            and self.final_only_accuracy >= 0.999999
            and self.premature_commit_rate == 0.0
            and self.missed_commit_rate == 0.0
        )

    def diagnosis(self) -> ProbeDiagnosis:
        return ProbeDiagnosis(
            probe_id=self.probe_id,
            sample_count=self.hypothesis_rows,
            home_count=self.home_count,
            learning_signal_gaps=int(self.trivial_policy_saturates),
            notes=(
                (
                    "final-only policy saturates commit metric; add early-safe "
                    "commit opportunities before training a commit policy"
                )
                if self.trivial_policy_saturates
                else "streaming supervision contains non-trivial timing signal"
            ,),
        )
