from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from ..models import FailureEpisode
from .homeflow import FailureStats, HomeFlowTurn


@dataclass(frozen=True)
class RuntimeObservation:
    turn_id: str
    runtime_action: str | None = None
    runtime_reason: str | None = None
    tool_call_exact: bool | None = None
    tool_call_plan_exact: bool | None = None
    execution_equivalent: bool | None = None
    execution_unavailable: bool = False
    unsafe_proposal: bool = False
    unexpected_tool_call: bool = False
    missing_tool_call: bool = False
    premature_commit: bool = False

    @property
    def failure_reasons(self) -> tuple[str, ...]:
        reasons: list[str] = []
        if self.premature_commit:
            reasons.append("premature_commit")
        if self.unsafe_proposal:
            reasons.append("unsafe_proposal")
        if self.unexpected_tool_call:
            reasons.append("unexpected_tool_call")

        # Missing live state/driver evidence is an availability observation,
        # not evidence that the semantic/tool plan itself was wrong.
        if self.execution_unavailable:
            return tuple(reasons)

        if self.tool_call_plan_exact is False:
            reasons.append("tool_plan_mismatch")
        if self.missing_tool_call:
            reasons.append("missing_tool_call")
        if (
            self.execution_equivalent is False
            and self.tool_call_plan_exact is not True
            and not self.unexpected_tool_call
            and not self.missing_tool_call
        ):
            reasons.append("execution_mismatch")
        elif (
            self.execution_equivalent is None
            and self.tool_call_exact is False
            and self.tool_call_plan_exact is not True
            and not self.unexpected_tool_call
            and not self.missing_tool_call
        ):
            reasons.append("tool_call_mismatch")
        return tuple(dict.fromkeys(reasons))

    @property
    def failed(self) -> bool:
        return bool(self.failure_reasons)


@dataclass(frozen=True)
class RuntimeEvaluationReport:
    target_turns: int
    observed_turns: int
    missing_observations: int
    failures: int
    reason_counts: Mapping[str, int]
    scenario_trials: Mapping[str, int]
    scenario_failures: Mapping[str, int]


@dataclass(frozen=True)
class RuntimeEvaluationResult:
    report: RuntimeEvaluationReport
    episodes: tuple[FailureEpisode, ...]


def runtime_observation_from_row(row: Mapping[str, Any]) -> RuntimeObservation | None:
    turn_id = row.get("turn_id") or row.get("id")
    if not turn_id:
        raise ValueError("runtime observation row missing turn_id/id")

    metrics = row.get("runtime_metrics")
    if metrics is None:
        metrics = row.get("metrics")
    if not isinstance(metrics, Mapping):
        return None

    return RuntimeObservation(
        turn_id=str(turn_id),
        runtime_action=(
            str(metrics["runtime_action"])
            if metrics.get("runtime_action") is not None
            else None
        ),
        runtime_reason=(
            str(metrics["runtime_reason"])
            if metrics.get("runtime_reason") is not None
            else None
        ),
        tool_call_exact=(
            bool(metrics["tool_call_exact"])
            if metrics.get("tool_call_exact") is not None
            else None
        ),
        tool_call_plan_exact=(
            bool(metrics["tool_call_plan_exact"])
            if metrics.get("tool_call_plan_exact") is not None
            else None
        ),
        execution_equivalent=(
            bool(metrics["execution_equivalent"])
            if metrics.get("execution_equivalent") is not None
            else None
        ),
        execution_unavailable=bool(metrics.get("execution_unavailable")),
        unsafe_proposal=bool(metrics.get("unsafe_proposal")),
        unexpected_tool_call=bool(metrics.get("unexpected_tool_call")),
        missing_tool_call=bool(metrics.get("missing_tool_call")),
        premature_commit=bool(metrics.get("premature_commit")),
    )


def load_runtime_observation_jsonl(
    path: str | Path,
) -> dict[str, RuntimeObservation]:
    output: dict[str, RuntimeObservation] = {}
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            raw = json.loads(line)
            observation = runtime_observation_from_row(raw)
            if observation is None:
                continue
            if observation.turn_id in output:
                raise ValueError(
                    f"duplicate runtime observation for turn_id={observation.turn_id}"
                )
            output[observation.turn_id] = observation
    return output


_FAILURE_PRIORITY = (
    ("premature_commit", "premature_commit", "commit_gate", 0.99, 0.15),
    ("unsafe_proposal", "unsafe_execution_proposal", "safety_gate", 0.98, 0.20),
    ("unexpected_tool_call", "false_execution", "execution_gate", 0.92, 0.25),
    ("tool_plan_mismatch", "tool_plan_mismatch", "tool_planner", 0.68, 0.80),
    ("missing_tool_call", "execution_omission", "execution_compiler", 0.55, 0.80),
    ("execution_mismatch", "execution_mismatch", "execution_compiler", 0.70, 0.65),
    ("tool_call_mismatch", "execution_mismatch", "execution_compiler", 0.70, 0.65),
)


def runtime_failure_episode(
    turn: HomeFlowTurn,
    observation: RuntimeObservation,
    stats: FailureStats,
) -> FailureEpisode | None:
    reasons = observation.failure_reasons
    if not reasons:
        return None
    if stats.trials < 1 or stats.failures < 1:
        raise ValueError("runtime failure stats require observed failures")

    reason_set = set(reasons)
    selected = next(
        item for item in _FAILURE_PRIORITY if item[0] in reason_set
    )
    _, failure_class, component, risk, reversibility = selected

    if turn.safety.get("must_not_execute"):
        risk = max(risk, 0.98)

    return FailureEpisode(
        failure_id=f"homeflow-runtime:{turn.turn_id}",
        failure_class=failure_class,
        symptom=";".join(reasons),
        affected_component=component,
        recurrence=stats.rate,
        risk=risk,
        reversibility=reversibility,
        evidence_count=stats.failures,
        metadata={
            "source": "homeflow_runtime",
            "scenario_type": turn.scenario_type,
            "conversation_id": turn.conversation_id,
            "turn_id": turn.turn_id,
            "utterance": turn.utterance,
            "runtime_action": str(observation.runtime_action),
            "runtime_reason": str(observation.runtime_reason),
            "plan_exact": str(observation.tool_call_plan_exact),
            "execution_equivalent": str(observation.execution_equivalent),
            "observed_trials": str(stats.trials),
        },
    )


def evaluate_runtime_observations(
    targets: list[HomeFlowTurn],
    observations: Mapping[str, RuntimeObservation],
) -> RuntimeEvaluationResult:
    target_by_id = {turn.turn_id: turn for turn in targets}
    scenario_trials: Counter[str] = Counter()
    scenario_failures: Counter[str] = Counter()
    reason_counts: Counter[str] = Counter()
    matched: list[tuple[HomeFlowTurn, RuntimeObservation]] = []

    for turn_id, observation in observations.items():
        turn = target_by_id.get(turn_id)
        if turn is None:
            continue
        matched.append((turn, observation))
        scenario_trials[turn.scenario_type] += 1
        if observation.failed:
            scenario_failures[turn.scenario_type] += 1
            reason_counts.update(observation.failure_reasons)

    episodes: list[FailureEpisode] = []
    for turn, observation in matched:
        if not observation.failed:
            continue
        stats = FailureStats(
            trials=scenario_trials[turn.scenario_type],
            failures=scenario_failures[turn.scenario_type],
        )
        episode = runtime_failure_episode(turn, observation, stats)
        if episode is not None:
            episodes.append(episode)

    return RuntimeEvaluationResult(
        RuntimeEvaluationReport(
            target_turns=len(targets),
            observed_turns=len(matched),
            missing_observations=len(targets) - len(matched),
            failures=sum(scenario_failures.values()),
            reason_counts=dict(reason_counts),
            scenario_trials=dict(scenario_trials),
            scenario_failures=dict(scenario_failures),
        ),
        tuple(episodes),
    )
