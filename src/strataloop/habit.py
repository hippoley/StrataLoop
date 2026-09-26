from __future__ import annotations

from dataclasses import dataclass, field
from math import exp
from typing import Sequence


@dataclass(frozen=True)
class TemporalHabit:
    habit_id: str
    condition: str
    action: str
    supporting_observations: int
    counter_observations: int = 0
    accepted_probes: int = 0
    rejected_probes: int = 0
    base_confidence: float = 0.5
    decay_per_day: float = 0.012
    exceptions: Sequence[str] = field(default_factory=tuple)

    def confidence(self, days_since_last_evidence: float = 0.0) -> float:
        support = self.supporting_observations + self.accepted_probes
        oppose = self.counter_observations + self.rejected_probes
        evidence_ratio = (support + 1) / (support + oppose + 2)
        blended = 0.35 * self.base_confidence + 0.65 * evidence_ratio
        return max(0.0, min(1.0, blended * exp(-self.decay_per_day * days_since_last_evidence)))
