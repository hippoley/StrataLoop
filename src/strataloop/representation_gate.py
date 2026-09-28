from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class RepresentationDecision(str, Enum):
    CONTINUE_FAMILY_SEARCH = "continue_family_search"
    CHANGE_OBJECTIVE_OR_REPRESENTATION = "change_objective_or_representation"


@dataclass(frozen=True)
class StructuralCollapseObservation:
    family: str
    teacher_nonempty_frame_rate: float
    predicted_nonempty_frame_rate: float
    shadow_score: float
    raw_prediction_unique_count: int

    def __post_init__(self) -> None:
        for name in (
            "teacher_nonempty_frame_rate",
            "predicted_nonempty_frame_rate",
            "shadow_score",
        ):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1]")
        if self.raw_prediction_unique_count < 1:
            raise ValueError("raw_prediction_unique_count must be positive")


@dataclass(frozen=True)
class RepresentationAssessment:
    decision: RepresentationDecision
    reason: str
    observed_families: tuple[str, ...]
    max_predicted_nonempty_frame_rate: float
    teacher_nonempty_frame_rate: float
    shadow_score_spread: float


class RepresentationGate:
    """Detect shared structural collapse across independent model families."""

    def __init__(
        self,
        *,
        min_teacher_nonempty_rate: float = 0.8,
        max_collapsed_nonempty_rate: float = 0.05,
        max_shadow_spread: float = 0.02,
    ) -> None:
        self.min_teacher_nonempty_rate = min_teacher_nonempty_rate
        self.max_collapsed_nonempty_rate = max_collapsed_nonempty_rate
        self.max_shadow_spread = max_shadow_spread

    def assess(
        self,
        observations: Iterable[StructuralCollapseObservation],
    ) -> RepresentationAssessment:
        observations = tuple(observations)
        if len(observations) < 2:
            raise ValueError(
                "representation diagnosis requires at least two model families"
            )
        families = tuple(item.family for item in observations)
        if len(set(families)) != len(families):
            raise ValueError("observations must come from distinct families")

        teacher_rates = [
            item.teacher_nonempty_frame_rate for item in observations
        ]
        teacher_rate = min(teacher_rates)
        predicted_max = max(
            item.predicted_nonempty_frame_rate for item in observations
        )
        shadow_scores = [item.shadow_score for item in observations]
        shadow_spread = max(shadow_scores) - min(shadow_scores)

        shared_collapse = (
            teacher_rate >= self.min_teacher_nonempty_rate
            and predicted_max <= self.max_collapsed_nonempty_rate
            and shadow_spread <= self.max_shadow_spread
        )

        if shared_collapse:
            return RepresentationAssessment(
                decision=RepresentationDecision.CHANGE_OBJECTIVE_OR_REPRESENTATION,
                reason=(
                    "independent model families collapse to action-empty outputs "
                    "despite predominantly action-bearing teacher targets; stop "
                    "backbone hopping and test the shared objective/representation"
                ),
                observed_families=families,
                max_predicted_nonempty_frame_rate=predicted_max,
                teacher_nonempty_frame_rate=teacher_rate,
                shadow_score_spread=shadow_spread,
            )

        return RepresentationAssessment(
            decision=RepresentationDecision.CONTINUE_FAMILY_SEARCH,
            reason=(
                "the observed families do not share the same structural collapse; "
                "architecture-level search remains a live hypothesis"
            ),
            observed_families=families,
            max_predicted_nonempty_frame_rate=predicted_max,
            teacher_nonempty_frame_rate=teacher_rate,
            shadow_score_spread=shadow_spread,
        )
