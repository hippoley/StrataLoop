from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class LearningFamilyDecision(str, Enum):
    CONTINUE = "continue"
    DOUBLE_DOWN = "double_down"
    KILL_CURRENT_SCALING_STRATEGY = "kill_current_scaling_strategy"


@dataclass(frozen=True)
class LearningCurvePoint:
    experiment_id: str
    family: str
    train_examples: int
    steps: int
    parameters: int
    adaptation_wall_time_s: float
    train_loss: float | None
    dev_loss: float | None
    incumbent_score: float
    shadow_score: float
    input_protocol: str = "unspecified"

    def __post_init__(self) -> None:
        if self.train_examples < 1:
            raise ValueError("train_examples must be positive")
        if self.steps < 1:
            raise ValueError("steps must be positive")
        if self.parameters < 1:
            raise ValueError("parameters must be positive")
        if self.adaptation_wall_time_s < 0:
            raise ValueError("adaptation_wall_time_s must be non-negative")
        for name in ("incumbent_score", "shadow_score"):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1]")

    @property
    def relative_shadow_gain(self) -> float:
        """Shadow quality relative to the incumbent on the same cohort."""
        return self.shadow_score - self.incumbent_score


@dataclass(frozen=True)
class LearningCurveAssessment:
    decision: LearningFamilyDecision
    family: str
    reason: str
    earliest_relative_gain: float
    latest_relative_gain: float
    relative_gain_delta: float
    train_examples_multiplier: float
    steps_multiplier: float
    parameters_multiplier: float
    wall_time_multiplier: float
    dev_loss_delta: float | None

    @property
    def should_stop_scaling(self) -> bool:
        return (
            self.decision
            is LearningFamilyDecision.KILL_CURRENT_SCALING_STRATEGY
        )


class LearningFamilyBudgetGate:
    """Decide whether another scaling round is justified by reality evidence.

    This gate is deliberately family-specific. A failed scaling strategy does
    not imply that all weight adaptation should stop. It only blocks spending
    more budget on the same family/objective when more data/steps/parameters
    improve optimization loss but fail to improve held-out shadow behavior.
    """

    def __init__(
        self,
        *,
        min_relative_gain_lift: float = 0.02,
        double_down_margin: float = 0.0,
    ) -> None:
        if min_relative_gain_lift < 0:
            raise ValueError("min_relative_gain_lift must be non-negative")
        self.min_relative_gain_lift = min_relative_gain_lift
        self.double_down_margin = double_down_margin

    @staticmethod
    def _resource_scaled(before: LearningCurvePoint, after: LearningCurvePoint) -> bool:
        non_decreasing = (
            after.train_examples >= before.train_examples
            and after.steps >= before.steps
            and after.parameters >= before.parameters
            and after.adaptation_wall_time_s >= before.adaptation_wall_time_s
        )
        strictly_more = (
            after.train_examples > before.train_examples
            or after.steps > before.steps
            or after.parameters > before.parameters
            or after.adaptation_wall_time_s > before.adaptation_wall_time_s
        )
        return non_decreasing and strictly_more

    def assess(
        self,
        points: Iterable[LearningCurvePoint],
    ) -> LearningCurveAssessment:
        ordered = tuple(points)
        if len(ordered) < 2:
            raise ValueError("learning-family gate requires at least two points")

        families = {point.family for point in ordered}
        if len(families) != 1:
            raise ValueError("all learning-curve points must belong to one family")

        protocols = {point.input_protocol for point in ordered}
        if len(protocols) != 1:
            raise ValueError(
                "learning-curve points use different visible-input "
                "materialization protocols"
            )

        before = ordered[0]
        after = ordered[-1]
        if not self._resource_scaled(before, after):
            raise ValueError(
                "latest learning-curve point must scale non-decreasing resources"
            )

        earliest_gain = before.relative_shadow_gain
        latest_gain = after.relative_shadow_gain
        gain_delta = latest_gain - earliest_gain
        dev_loss_delta = (
            after.dev_loss - before.dev_loss
            if before.dev_loss is not None and after.dev_loss is not None
            else None
        )

        optimized_loss = (
            dev_loss_delta is not None and dev_loss_delta < 0
        )
        clearly_better = gain_delta >= self.min_relative_gain_lift
        beats_incumbent = latest_gain > self.double_down_margin

        if beats_incumbent:
            decision = LearningFamilyDecision.DOUBLE_DOWN
            reason = (
                f"{after.family} shadow now beats its cohort incumbent by "
                f"{latest_gain:+.4f}; another family-specific investment round "
                "is justified before production authority."
            )
        elif clearly_better:
            decision = LearningFamilyDecision.CONTINUE
            reason = (
                f"{after.family} improved incumbent-relative shadow quality by "
                f"{gain_delta:+.4f}, enough to justify another bounded probe."
            )
        elif optimized_loss:
            decision = LearningFamilyDecision.KILL_CURRENT_SCALING_STRATEGY
            reason = (
                f"{after.family} consumed more data/steps/parameters and reduced "
                f"dev loss by {dev_loss_delta:+.4f}, but incumbent-relative "
                f"shadow quality changed by only {gain_delta:+.4f}. Stop funding "
                "this scaling strategy and move budget to another learning family."
            )
        else:
            decision = LearningFamilyDecision.KILL_CURRENT_SCALING_STRATEGY
            reason = (
                f"{after.family} consumed more resources without a sufficient "
                f"reality-metric lift ({gain_delta:+.4f}). Stop this scaling "
                "strategy until a materially different hypothesis is proposed."
            )

        def ratio(new: float, old: float) -> float:
            if old == 0:
                return float("inf") if new > 0 else 1.0
            return new / old

        return LearningCurveAssessment(
            decision=decision,
            family=after.family,
            reason=reason,
            earliest_relative_gain=earliest_gain,
            latest_relative_gain=latest_gain,
            relative_gain_delta=gain_delta,
            train_examples_multiplier=ratio(
                after.train_examples, before.train_examples
            ),
            steps_multiplier=ratio(after.steps, before.steps),
            parameters_multiplier=ratio(after.parameters, before.parameters),
            wall_time_multiplier=ratio(
                after.adaptation_wall_time_s,
                before.adaptation_wall_time_s,
            ),
            dev_loss_delta=dev_loss_delta,
        )
