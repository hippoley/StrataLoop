from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class ShadowFamilyResult:
    family: str
    candidate_id: str
    cohort_sha256: str
    incumbent_score: float
    shadow_score: float
    latency_ms: float
    runtime_ram_mb: float

    @property
    def relative_gain(self) -> float:
        return self.shadow_score - self.incumbent_score


@dataclass(frozen=True)
class ShadowFamilyRanking:
    cohort_sha256: str
    ranked: tuple[ShadowFamilyResult, ...]

    @property
    def winner(self) -> ShadowFamilyResult:
        return self.ranked[0]


class CrossFamilyShadowArena:
    """Compare learning families only on the exact same shadow cohort."""

    def rank(
        self,
        results: Iterable[ShadowFamilyResult],
    ) -> ShadowFamilyRanking:
        results = tuple(results)
        if len(results) < 2:
            raise ValueError("cross-family arena requires at least two results")

        cohorts = {item.cohort_sha256 for item in results}
        if len(cohorts) != 1:
            raise ValueError(
                "cross-family shadow comparison requires identical cohort_sha256"
            )

        families = [item.family for item in results]
        if len(families) != len(set(families)):
            raise ValueError(
                "cross-family arena accepts at most one result per family"
            )

        ranked = tuple(
            sorted(
                results,
                key=lambda item: (
                    item.relative_gain,
                    item.shadow_score,
                    -item.latency_ms,
                    -item.runtime_ram_mb,
                ),
                reverse=True,
            )
        )
        return ShadowFamilyRanking(
            cohort_sha256=next(iter(cohorts)),
            ranked=ranked,
        )
