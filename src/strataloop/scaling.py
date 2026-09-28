from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Sequence


class ScalingAction(str, Enum):
    COLLECT_NEXT_POINT = "collect_next_point"
    DOUBLE_DOWN = "double_down"
    ENTER_SHADOW_ARENA = "enter_shadow_arena"
    SWITCH_ARCHITECTURE = "switch_architecture"
    KILL_BRANCH = "kill_branch"


@dataclass(frozen=True)
class LearningCurvePoint:
    """One measured adaptation budget rung for the same model family.

    Scores must come from the same metric semantics. Cohorts may grow only when
    callers explicitly mark them as comparable family-level validation probes;
    a point itself never claims final held-out or production authority.
    """

    experiment_id: str
    architecture: str
    model_sha256: str
    train_examples: int
    train_homes: int
    optimizer_steps: int
    adaptation_seconds: float
    shadow_score: float
    incumbent_score: float
    runtime_p95_ms: float
    peak_rss_mb: float
    validation_homes: int
    validation_examples: int

    def __post_init__(self) -> None:
        if self.train_examples < 1 or self.optimizer_steps < 1:
            raise ValueError("training examples and optimizer steps must be positive")
        if self.train_homes < 1 or self.validation_homes < 1:
            raise ValueError("train/validation home counts must be positive")
        if self.validation_examples < 1:
            raise ValueError("validation_examples must be positive")
        if self.adaptation_seconds < 0:
            raise ValueError("adaptation_seconds must be non-negative")
        if not 0.0 <= self.shadow_score <= 1.0:
            raise ValueError("shadow_score must be in [0, 1]")
        if not 0.0 <= self.incumbent_score <= 1.0:
            raise ValueError("incumbent_score must be in [0, 1]")
        if self.runtime_p95_ms < 0 or self.peak_rss_mb < 0:
            raise ValueError("runtime resources must be non-negative")

    @property
    def gap_to_incumbent(self) -> float:
        return self.incumbent_score - self.shadow_score

    @property
    def beats_incumbent(self) -> bool:
        return self.shadow_score > self.incumbent_score


@dataclass(frozen=True)
class ScalingDecision:
    action: ScalingAction
    reason: str
    score_gain: float | None = None
    gap_closed: float | None = None
    extra_adaptation_seconds: float | None = None
    gain_per_extra_minute: float | None = None


class LearningCurveGate:
    """Reality-first stop rule for repeated weight-scaling experiments.

    It prevents a self-improving system from interpreting "we can spend more
    compute" as evidence that it should. A branch earns another budget rung only
    after a larger, honestly measured experiment closes enough of the shadow
    quality gap to justify its added adaptation cost.
    """

    def __init__(
        self,
        *,
        min_score_gain: float = 0.03,
        min_gap_fraction_closed: float = 0.10,
        max_points_without_progress: int = 2,
        max_runtime_regression_ms: float | None = None,
        max_rss_regression_mb: float | None = None,
    ) -> None:
        if min_score_gain < 0:
            raise ValueError("min_score_gain must be non-negative")
        if not 0.0 <= min_gap_fraction_closed <= 1.0:
            raise ValueError("min_gap_fraction_closed must be in [0, 1]")
        if max_points_without_progress < 1:
            raise ValueError("max_points_without_progress must be >= 1")
        self.min_score_gain = min_score_gain
        self.min_gap_fraction_closed = min_gap_fraction_closed
        self.max_points_without_progress = max_points_without_progress
        self.max_runtime_regression_ms = max_runtime_regression_ms
        self.max_rss_regression_mb = max_rss_regression_mb

    def decide(
        self,
        points: Sequence[LearningCurvePoint],
    ) -> ScalingDecision:
        if not points:
            return ScalingDecision(
                ScalingAction.COLLECT_NEXT_POINT,
                "no measured learning-curve point exists",
            )

        architectures = {point.architecture for point in points}
        if len(architectures) != 1:
            raise ValueError(
                "LearningCurveGate compares one architecture family at a time"
            )

        latest = points[-1]
        if latest.beats_incumbent:
            return ScalingDecision(
                ScalingAction.ENTER_SHADOW_ARENA,
                (
                    f"{latest.architecture} shadow score "
                    f"{latest.shadow_score:.4f} beats incumbent "
                    f"{latest.incumbent_score:.4f}; stop scaling blindly and "
                    "enter ordinary Arena/held-out promotion"
                ),
            )

        if len(points) == 1:
            return ScalingDecision(
                ScalingAction.COLLECT_NEXT_POINT,
                (
                    "one budget rung cannot identify a learning curve; collect "
                    "one larger, home-disjoint validation point before scaling again"
                ),
            )

        previous = points[-2]
        score_gain = latest.shadow_score - previous.shadow_score
        previous_gap = max(previous.gap_to_incumbent, 0.0)
        latest_gap = max(latest.gap_to_incumbent, 0.0)
        gap_closed = previous_gap - latest_gap
        gap_fraction_closed = (
            gap_closed / previous_gap if previous_gap > 0 else 0.0
        )
        extra_seconds = latest.adaptation_seconds - previous.adaptation_seconds
        gain_per_extra_minute = (
            score_gain / (extra_seconds / 60.0)
            if extra_seconds > 0
            else None
        )

        if (
            self.max_runtime_regression_ms is not None
            and latest.runtime_p95_ms - previous.runtime_p95_ms
            > self.max_runtime_regression_ms
        ):
            return ScalingDecision(
                ScalingAction.SWITCH_ARCHITECTURE,
                (
                    "larger training improved or changed the candidate but "
                    "runtime p95 regressed beyond the configured scaling budget"
                ),
                score_gain,
                gap_closed,
                extra_seconds,
                gain_per_extra_minute,
            )

        if (
            self.max_rss_regression_mb is not None
            and latest.peak_rss_mb - previous.peak_rss_mb
            > self.max_rss_regression_mb
        ):
            return ScalingDecision(
                ScalingAction.SWITCH_ARCHITECTURE,
                (
                    "larger training increased peak RSS beyond the configured "
                    "scaling budget"
                ),
                score_gain,
                gap_closed,
                extra_seconds,
                gain_per_extra_minute,
            )

        meaningful = (
            score_gain >= self.min_score_gain
            and gap_fraction_closed >= self.min_gap_fraction_closed
        )
        if meaningful:
            return ScalingDecision(
                ScalingAction.DOUBLE_DOWN,
                (
                    f"larger {latest.architecture} budget gained "
                    f"{score_gain:+.4f} and closed "
                    f"{gap_fraction_closed:.1%} of the remaining incumbent gap"
                ),
                score_gain,
                gap_closed,
                extra_seconds,
                gain_per_extra_minute,
            )

        # Count consecutive transitions that failed to meet the progress gate.
        stalled_transitions = 0
        for before, after in zip(reversed(points[:-1]), reversed(points[1:])):
            transition_gain = after.shadow_score - before.shadow_score
            before_gap = max(before.gap_to_incumbent, 0.0)
            after_gap = max(after.gap_to_incumbent, 0.0)
            transition_fraction = (
                (before_gap - after_gap) / before_gap
                if before_gap > 0
                else 0.0
            )
            if (
                transition_gain >= self.min_score_gain
                and transition_fraction >= self.min_gap_fraction_closed
            ):
                break
            stalled_transitions += 1

        action = (
            ScalingAction.KILL_BRANCH
            if stalled_transitions >= self.max_points_without_progress
            else ScalingAction.SWITCH_ARCHITECTURE
        )
        return ScalingDecision(
            action,
            (
                f"larger budget gained only {score_gain:+.4f} and closed "
                f"{gap_fraction_closed:.1%} of the incumbent gap; "
                f"{stalled_transitions} consecutive scaling transition(s) "
                "failed the progress gate"
            ),
            score_gain,
            gap_closed,
            extra_seconds,
            gain_per_extra_minute,
        )
