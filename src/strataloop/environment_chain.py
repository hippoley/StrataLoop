"""MFL-inspired composition contracts for chained and fan-out research.

This module records typed environment handoffs and frontier-normalized results.
It is a low-cost contract layer, not a reproduction of Mini-Frontier-Lab and
not evidence that StrataLoop has achieved recursive self-improvement.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import math
import re
from typing import Callable, Mapping, Sequence


_HEX_256 = re.compile(r"^[0-9a-f]{64}$")


class MetricDirection(str, Enum):
    HIGHER_IS_BETTER = "higher_is_better"
    LOWER_IS_BETTER = "lower_is_better"


class StageStatus(str, Enum):
    COMPLETED = "completed"
    BUDGET_EXCEEDED = "budget_exceeded"
    INVALID_DELIVERABLE = "invalid_deliverable"
    INVALID_METRIC = "invalid_metric"
    MISSING_OUTPUT = "missing_output"
    INVALID_OUTPUT = "invalid_output"


class ResearchMove(str, Enum):
    EXPLORE = "explore"
    BUILD = "build"
    TRAIN = "train"
    EVALUATE = "evaluate"
    TUNE = "tune"
    PIVOT = "pivot"
    DEBUG = "debug"
    DELIVER = "deliver"
    STOP = "stop"


def _require_digest(value: str, name: str) -> None:
    if not isinstance(value, str) or not _HEX_256.fullmatch(value):
        raise ValueError(f"{name} must be a lowercase SHA-256 hex digest")


def _canonical_payload(payload: Mapping[str, object]) -> str:
    if not isinstance(payload, Mapping):
        raise TypeError("artifact payload must be a mapping")
    try:
        encoded = json.dumps(
            dict(payload),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("artifact payload must be finite JSON data") from exc
    return encoded


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EnvironmentArtifact:
    """Immutable JSON artifact passed between research environments."""

    artifact_id: str
    kind: str
    schema_version: str
    producer_environment: str
    payload_json: str
    payload_sha256: str
    parent_sha256: str | None = None

    def __post_init__(self) -> None:
        for name in ("artifact_id", "kind", "schema_version", "producer_environment"):
            if not getattr(self, name):
                raise ValueError(f"{name} is required")
        _require_digest(self.payload_sha256, "payload_sha256")
        if self.parent_sha256 is not None:
            _require_digest(self.parent_sha256, "parent_sha256")
        if _sha256_text(self.payload_json) != self.payload_sha256:
            raise ValueError("artifact payload digest mismatch")
        try:
            parsed = json.loads(self.payload_json)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("artifact payload_json is invalid JSON") from exc
        if not isinstance(parsed, dict):
            raise ValueError("artifact payload must decode to a JSON object")

    @property
    def payload(self) -> dict[str, object]:
        """Return a fresh copy so an environment cannot mutate the hand-off."""
        return json.loads(self.payload_json)

    @property
    def artifact_sha256(self) -> str:
        """Digest the complete envelope, not just payload bytes."""
        envelope = json.dumps(
            {
                "artifact_id": self.artifact_id,
                "kind": self.kind,
                "schema_version": self.schema_version,
                "producer_environment": self.producer_environment,
                "payload_sha256": self.payload_sha256,
                "parent_sha256": self.parent_sha256,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        return _sha256_text(envelope)

    @classmethod
    def create(
        cls,
        *,
        artifact_id: str,
        kind: str,
        schema_version: str,
        producer_environment: str,
        payload: Mapping[str, object],
        parent_sha256: str | None = None,
    ) -> "EnvironmentArtifact":
        payload_json = _canonical_payload(payload)
        return cls(
            artifact_id=artifact_id,
            kind=kind,
            schema_version=schema_version,
            producer_environment=producer_environment,
            payload_json=payload_json,
            payload_sha256=_sha256_text(payload_json),
            parent_sha256=parent_sha256,
        )


@dataclass(frozen=True)
class EnvironmentSpec:
    """Pinned contract for one independently executed research environment."""

    environment_id: str
    domain: str
    input_kind: str
    input_schema_version: str
    output_kind: str
    output_schema_version: str
    metric_name: str
    baseline: float
    frontier: float
    direction: MetricDirection
    cohort_sha256: str
    evaluator_revision: str
    grader_sha256: str
    environment_revision: str
    budget_ns: int

    def __post_init__(self) -> None:
        for name in (
            "environment_id",
            "domain",
            "input_kind",
            "input_schema_version",
            "output_kind",
            "output_schema_version",
            "metric_name",
            "evaluator_revision",
            "environment_revision",
        ):
            if not getattr(self, name):
                raise ValueError(f"{name} is required")
        if not isinstance(self.direction, MetricDirection):
            raise ValueError("direction must be a MetricDirection")
        _require_digest(self.cohort_sha256, "cohort_sha256")
        _require_digest(self.grader_sha256, "grader_sha256")
        if (
            isinstance(self.baseline, bool)
            or isinstance(self.frontier, bool)
            or not math.isfinite(float(self.baseline))
            or not math.isfinite(float(self.frontier))
        ):
            raise ValueError("baseline and frontier must be finite numbers")
        if self.direction is MetricDirection.HIGHER_IS_BETTER:
            if self.frontier <= self.baseline:
                raise ValueError("higher-is-better frontier must exceed baseline")
        elif self.frontier >= self.baseline:
            raise ValueError("lower-is-better frontier must be below baseline")
        if type(self.budget_ns) is not int or self.budget_ns <= 0:
            raise ValueError("budget_ns must be a positive integer")


def frontier_score(
    value: float,
    baseline: float,
    frontier: float,
    direction: MetricDirection,
) -> float:
    """Normalize progress from baseline (0) to frontier (1), clipped to [0, 1]."""
    if isinstance(value, bool) or not math.isfinite(float(value)):
        raise ValueError("metric value must be a finite number")
    if isinstance(baseline, bool) or isinstance(frontier, bool):
        raise ValueError("baseline and frontier must be numeric")
    if not math.isfinite(float(baseline)) or not math.isfinite(float(frontier)):
        raise ValueError("baseline and frontier must be finite")
    if direction is MetricDirection.HIGHER_IS_BETTER:
        if frontier <= baseline:
            raise ValueError("higher-is-better frontier must exceed baseline")
        raw = (float(value) - float(baseline)) / (float(frontier) - float(baseline))
    elif direction is MetricDirection.LOWER_IS_BETTER:
        if frontier >= baseline:
            raise ValueError("lower-is-better frontier must be below baseline")
        raw = (float(baseline) - float(value)) / (float(baseline) - float(frontier))
    else:
        raise ValueError("unknown metric direction")
    return min(1.0, max(0.0, raw))


@dataclass(frozen=True)
class StageExecution:
    """Result returned by one environment runner."""

    output_payload: Mapping[str, object] | None
    metric_value: float | int | None
    cost_ns: int
    deliverable_valid: bool = True
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        if type(self.cost_ns) is not int or self.cost_ns < 0:
            raise ValueError("cost_ns must be a non-negative integer")
        if type(self.deliverable_valid) is not bool:
            raise ValueError("deliverable_valid must be boolean")


@dataclass(frozen=True)
class StageReceipt:
    environment_id: str
    domain: str
    input_artifact_sha256: str
    output_artifact_sha256: str | None
    metric_name: str
    metric_value: float | None
    frontier_score: float
    reached_frontier: bool
    cost_ns: int
    status: StageStatus
    cohort_sha256: str
    evaluator_revision: str
    grader_sha256: str
    reason: str | None = None
    output_payload_bytes: int = 0


@dataclass(frozen=True)
class ChainReceipt:
    chain_id: str
    stages: tuple[StageReceipt, ...]
    complete: bool
    total_cost_ns: int
    final_artifact_sha256: str
    rsi_verified: bool = False
    scope: str = "environment handoff contract; not an RSI result"


@dataclass(frozen=True)
class FanoutReceipt:
    fanout_id: str
    framework_artifact_sha256: str
    branches: tuple[ChainReceipt, ...]
    complete: bool
    rsi_verified: bool = False
    scope: str = "shared framework artifact across independent leaf cohorts"


Executor = Callable[[EnvironmentSpec, Mapping[str, object]], StageExecution]


def _validate_chain(stages: Sequence[EnvironmentSpec], initial: EnvironmentArtifact) -> None:
    if not stages:
        raise ValueError("at least one environment is required")
    ids = [stage.environment_id for stage in stages]
    if len(ids) != len(set(ids)):
        raise ValueError("environment_id values must be unique within a chain")
    if initial.kind != stages[0].input_kind:
        raise ValueError("initial artifact kind does not match first environment")
    if initial.schema_version != stages[0].input_schema_version:
        raise ValueError("initial artifact schema does not match first environment")
    for previous, current in zip(stages, stages[1:]):
        if previous.output_kind != current.input_kind:
            raise ValueError(
                f"handoff kind mismatch: {previous.environment_id} -> {current.environment_id}"
            )
        if previous.output_schema_version != current.input_schema_version:
            raise ValueError(
                f"handoff schema mismatch: {previous.environment_id} -> {current.environment_id}"
            )


def run_chain(
    chain_id: str,
    stages: Sequence[EnvironmentSpec],
    initial_artifact: EnvironmentArtifact,
    executor: Executor,
) -> ChainReceipt:
    """Run a linear chain; stop at the first invalid or over-budget hand-off."""
    if not chain_id:
        raise ValueError("chain_id is required")
    _validate_chain(stages, initial_artifact)
    current = initial_artifact
    receipts: list[StageReceipt] = []
    total_cost_ns = 0

    for spec in stages:
        if current.kind != spec.input_kind or current.schema_version != spec.input_schema_version:
            raise ValueError("runtime handoff does not match environment input contract")
        result = executor(spec, current.payload)
        if not isinstance(result, StageExecution):
            raise TypeError("executor must return StageExecution")
        total_cost_ns += result.cost_ns

        metric: float | None = None
        output_payload_bytes = 0
        if (
            result.metric_value is not None
            and not isinstance(result.metric_value, bool)
            and isinstance(result.metric_value, (int, float))
            and math.isfinite(float(result.metric_value))
        ):
            metric = float(result.metric_value)

        if result.cost_ns > spec.budget_ns:
            status = StageStatus.BUDGET_EXCEEDED
            reason = result.failure_reason or "stage cost exceeded its declared budget"
            score = 0.0
            reached = False
            output_digest = None
        elif not result.deliverable_valid:
            status = StageStatus.INVALID_DELIVERABLE
            reason = result.failure_reason or "deliverable failed its validity contract"
            score = 0.0
            reached = False
            output_digest = None
        elif metric is None:
            status = StageStatus.INVALID_METRIC
            reason = result.failure_reason or "metric is missing, boolean or non-finite"
            score = 0.0
            reached = False
            output_digest = None
        elif result.output_payload is None:
            status = StageStatus.MISSING_OUTPUT
            reason = result.failure_reason or "valid stage must provide an output artifact"
            score = 0.0
            reached = False
            output_digest = None
        else:
            try:
                next_artifact = EnvironmentArtifact.create(
                    artifact_id=f"{chain_id}:{spec.environment_id}",
                    kind=spec.output_kind,
                    schema_version=spec.output_schema_version,
                    producer_environment=spec.environment_id,
                    payload=result.output_payload,
                    parent_sha256=current.artifact_sha256,
                )
            except (TypeError, ValueError) as exc:
                status = StageStatus.INVALID_OUTPUT
                reason = str(exc)
                score = 0.0
                reached = False
                output_digest = None
            else:
                status = StageStatus.COMPLETED
                reason = None
                score = frontier_score(
                    metric, spec.baseline, spec.frontier, spec.direction
                )
                reached = (
                    metric >= spec.frontier
                    if spec.direction is MetricDirection.HIGHER_IS_BETTER
                    else metric <= spec.frontier
                )
                output_digest = next_artifact.artifact_sha256
                output_payload_bytes = len(next_artifact.payload_json.encode("utf-8"))

        receipts.append(
            StageReceipt(
                environment_id=spec.environment_id,
                domain=spec.domain,
                input_artifact_sha256=current.artifact_sha256,
                output_artifact_sha256=output_digest,
                metric_name=spec.metric_name,
                metric_value=metric,
                frontier_score=score,
                reached_frontier=reached,
                cost_ns=result.cost_ns,
                status=status,
                cohort_sha256=spec.cohort_sha256,
                evaluator_revision=spec.evaluator_revision,
                grader_sha256=spec.grader_sha256,
                reason=reason,
                output_payload_bytes=output_payload_bytes,
            )
        )
        if status is not StageStatus.COMPLETED:
            break
        current = next_artifact

    complete = len(receipts) == len(stages) and all(
        receipt.status is StageStatus.COMPLETED for receipt in receipts
    )
    return ChainReceipt(
        chain_id=chain_id,
        stages=tuple(receipts),
        complete=complete,
        total_cost_ns=total_cost_ns,
        final_artifact_sha256=current.artifact_sha256,
    )


def run_fanout(
    fanout_id: str,
    environments: Sequence[EnvironmentSpec],
    framework_artifact: EnvironmentArtifact,
    executor: Executor,
) -> FanoutReceipt:
    """Apply one immutable framework artifact to independent domain environments."""
    if not fanout_id:
        raise ValueError("fanout_id is required")
    if not environments:
        raise ValueError("at least one leaf environment is required")
    environment_ids = [item.environment_id for item in environments]
    domains = [item.domain for item in environments]
    cohorts = [item.cohort_sha256 for item in environments]
    if len(environment_ids) != len(set(environment_ids)):
        raise ValueError("environment_id values must be unique in fanout")
    if len(domains) != len(set(domains)):
        raise ValueError("fanout domains must be distinct")
    if len(cohorts) != len(set(cohorts)):
        raise ValueError("fanout cohorts must be independent")
    for item in environments:
        if (
            item.input_kind != framework_artifact.kind
            or item.input_schema_version != framework_artifact.schema_version
        ):
            raise ValueError("framework artifact does not satisfy every leaf input contract")

    branches = tuple(
        run_chain(
            f"{fanout_id}:{spec.environment_id}",
            (spec,),
            framework_artifact,
            executor,
        )
        for spec in environments
    )
    return FanoutReceipt(
        fanout_id=fanout_id,
        framework_artifact_sha256=framework_artifact.artifact_sha256,
        branches=branches,
        complete=all(branch.complete for branch in branches),
    )


def summarize_result_transitions(moves: Sequence[ResearchMove | str]) -> dict[str, object]:
    """Measure what agents do after reading results; this is descriptive, not a policy."""
    normalized: list[ResearchMove] = []
    for move in moves:
        try:
            normalized.append(move if isinstance(move, ResearchMove) else ResearchMove(move))
        except ValueError as exc:
            raise ValueError(f"unknown research move: {move!r}") from exc
    pivot_count = normalized.count(ResearchMove.PIVOT)
    tune_count = normalized.count(ResearchMove.TUNE)
    total = len(normalized)
    return {
        "schema": "strataloop.research-transitions.v0.1",
        "result_count": total,
        "pivot_count": pivot_count,
        "tune_count": tune_count,
        "pivot_rate": pivot_count / total if total else None,
        "tune_to_pivot_ratio": tune_count / pivot_count if pivot_count else None,
        "moves": {move.value: normalized.count(move) for move in ResearchMove},
        "scope": "observed next-move counts; not an autonomous pivot controller",
    }
