from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Sequence


class RealityAction(str, Enum):
    """Action to take *before* selecting a learning mechanism."""

    FIX_SAFETY = "fix_safety"
    FIX_EVALUATOR = "fix_evaluator"
    FIX_RUNTIME = "fix_runtime"
    FIX_ADAPTER = "fix_adapter"
    LEARN = "learn"
    RESTORE_ENVIRONMENT = "restore_environment"
    EXPAND_PROBE = "expand_probe"
    PROMOTE = "promote"


@dataclass(frozen=True)
class ProbeDiagnosis:
    """Evidence-classified outcome of a playable/reality probe.

    Counts are deliberately separated by cause.  A runtime capability gap or a
    stale sensor is not silently relabelled as a semantic/model failure.
    """

    probe_id: str
    sample_count: int
    home_count: int = 1
    safety_violations: int = 0
    evaluator_gaps: int = 0
    runtime_capability_gaps: int = 0
    adapter_gaps: int = 0
    semantic_failures: int = 0
    environment_gaps: int = 0
    learning_signal_gaps: int = 0
    benchmark_headroom_gaps: int = 0
    production_verified: bool = False
    notes: Sequence[str] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        for name in (
            "sample_count",
            "home_count",
            "safety_violations",
            "evaluator_gaps",
            "runtime_capability_gaps",
            "adapter_gaps",
            "semantic_failures",
            "environment_gaps",
            "learning_signal_gaps",
            "benchmark_headroom_gaps",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be >= 0")
        if self.sample_count < 1:
            raise ValueError("sample_count must be >= 1")
        if self.home_count < 1:
            raise ValueError("home_count must be >= 1")


@dataclass(frozen=True)
class RealityDecision:
    primary: RealityAction
    reason: str
    follow_ups: tuple[RealityAction, ...] = ()

    @property
    def should_learn(self) -> bool:
        return self.primary is RealityAction.LEARN


class RealityRouter:
    """Decide whether learning is even the right intervention.

    LearningRouter answers *where should learning live?*
    RealityRouter answers the earlier question: *should this observation trigger
    learning at all, or is the real bottleneck measurement/runtime/environment?*
    """

    def decide(self, diagnosis: ProbeDiagnosis) -> RealityDecision:
        if diagnosis.safety_violations:
            return RealityDecision(
                RealityAction.FIX_SAFETY,
                f"{diagnosis.safety_violations} safety violation(s) observed; "
                "do not optimize around an unsafe execution boundary",
            )

        if diagnosis.evaluator_gaps:
            return RealityDecision(
                RealityAction.FIX_EVALUATOR,
                f"{diagnosis.evaluator_gaps} evaluator gap(s) make the current "
                "score an unreliable learning target",
            )

        if diagnosis.runtime_capability_gaps:
            return RealityDecision(
                RealityAction.FIX_RUNTIME,
                f"{diagnosis.runtime_capability_gaps} runtime capability gap(s) "
                "cannot be repaired by changing language policy alone",
            )

        if diagnosis.adapter_gaps:
            return RealityDecision(
                RealityAction.FIX_ADAPTER,
                f"{diagnosis.adapter_gaps} representation/adapter gap(s) observed",
            )

        if diagnosis.learning_signal_gaps:
            return RealityDecision(
                RealityAction.EXPAND_PROBE,
                f"{diagnosis.learning_signal_gaps} learning-signal gap(s) make "
                "the current supervision insufficient to justify training",
            )

        if diagnosis.benchmark_headroom_gaps:
            return RealityDecision(
                RealityAction.EXPAND_PROBE,
                f"{diagnosis.benchmark_headroom_gaps} benchmark-headroom gap(s): "
                "the incumbent has no actionable failures on the current probe, "
                "so additional learning cannot demonstrate positive Reality Delta",
            )

        if diagnosis.semantic_failures:
            return RealityDecision(
                RealityAction.LEARN,
                f"{diagnosis.semantic_failures} semantic failure(s) remain after "
                "measurement, runtime, adapter, and supervision causes were excluded",
            )

        if diagnosis.environment_gaps:
            return RealityDecision(
                RealityAction.RESTORE_ENVIRONMENT,
                f"{diagnosis.environment_gaps} case(s) lack the environment/state "
                "evidence needed to judge execution",
                (RealityAction.EXPAND_PROBE,),
            )

        if not diagnosis.production_verified:
            return RealityDecision(
                RealityAction.EXPAND_PROBE,
                "current probe is green but is not production evidence; increase "
                "cohort, homes, temporal depth, or physical contact before optimizing",
            )

        return RealityDecision(
            RealityAction.PROMOTE,
            "probe is green and production evidence is explicitly verified",
        )
