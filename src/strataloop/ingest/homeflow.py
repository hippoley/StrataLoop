from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from ..models import FailureEpisode
from .homeflow_canonical import canonicalize_delta, compare_deltas


@dataclass(frozen=True)
class HomeFlowTurn:
    conversation_id: str
    turn_id: str
    scenario_type: str
    utterance: str
    context: Mapping[str, Any]
    target_delta: Mapping[str, Any]
    streaming: Mapping[str, Any] | None = None

    @property
    def operation(self) -> str | None:
        return self.target_delta.get("op")

    @property
    def safety(self) -> Mapping[str, Any]:
        return (self.target_delta.get("metadata") or {}).get("safety") or {}


@dataclass(frozen=True)
class HomeFlowProfile:
    turns: int
    conversations: int
    multi_turn_conversations: int
    scenario_counts: Mapping[str, int]
    operation_counts: Mapping[str, int]
    risk_counts: Mapping[str, int]
    streaming_turns: int
    must_not_execute_turns: int
    need_clarification_turns: int


@dataclass(frozen=True)
class DeltaEvaluation:
    turn: HomeFlowTurn
    actual_delta: Mapping[str, Any]
    correct: bool
    mismatches: tuple[str, ...]
    diagnostics: tuple[str, ...] = ()


@dataclass(frozen=True)
class FailureStats:
    trials: int
    failures: int

    @property
    def rate(self) -> float:
        return self.failures / self.trials if self.trials else 0.0


def parse_homeflow_line(line: str) -> HomeFlowTurn:
    raw = json.loads(line)
    return HomeFlowTurn(
        conversation_id=str(raw["conversation_id"]),
        turn_id=str(raw["turn_id"]),
        scenario_type=str(raw["scenario_type"]),
        utterance=str(raw["utterance"]),
        context=raw.get("context") or {},
        target_delta=raw.get("target_delta") or {},
        streaming=raw.get("streaming"),
    )


def iter_homeflow_jsonl(path: str | Path) -> Iterator[HomeFlowTurn]:
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                yield parse_homeflow_line(line)
            except Exception as exc:
                raise ValueError(
                    f"invalid HomeFlow JSONL at line {line_number}: {exc}"
                ) from exc


def profile_homeflow(turns: Iterable[HomeFlowTurn]) -> HomeFlowProfile:
    scenario_counts: Counter[str] = Counter()
    operation_counts: Counter[str] = Counter()
    risk_counts: Counter[str] = Counter()
    conversation_counts: Counter[str] = Counter()
    streaming_turns = 0
    must_not_execute = 0
    need_clarification = 0
    total = 0

    for turn in turns:
        total += 1
        conversation_counts[turn.conversation_id] += 1
        scenario_counts[turn.scenario_type] += 1
        operation_counts[str(turn.operation)] += 1
        risk_counts[str(turn.safety.get("risk_level"))] += 1
        streaming_turns += int(bool(turn.streaming))
        must_not_execute += int(bool(turn.safety.get("must_not_execute")))
        need_clarification += int(
            any(
                node.get("resolution_status") == "need_clarification"
                for node in turn.target_delta.get("nodes") or []
            )
        )

    return HomeFlowProfile(
        turns=total,
        conversations=len(conversation_counts),
        multi_turn_conversations=sum(
            count > 1 for count in conversation_counts.values()
        ),
        scenario_counts=dict(scenario_counts),
        operation_counts=dict(operation_counts),
        risk_counts=dict(risk_counts),
        streaming_turns=streaming_turns,
        must_not_execute_turns=must_not_execute,
        need_clarification_turns=need_clarification,
    )


def semantic_fingerprint(delta: Mapping[str, Any]) -> tuple[Any, ...]:
    """Backward-compatible semantic-core fingerprint.

    Physical entity IDs, gold-only safety metadata, and literal historical
    task/node IDs are deliberately excluded.  Those belong to grounding/runtime
    evaluation, not text-to-GraphDelta semantic equivalence.
    """
    return canonicalize_delta(delta).core


def evaluate_delta(
    turn: HomeFlowTurn,
    actual_delta: Mapping[str, Any],
) -> DeltaEvaluation:
    comparison = compare_deltas(turn.target_delta, actual_delta)
    return DeltaEvaluation(
        turn=turn,
        actual_delta=actual_delta,
        correct=comparison.correct,
        mismatches=comparison.mismatches,
        diagnostics=comparison.diagnostics,
    )


_SCENARIO_COMPONENT = {
    "correction": ("correction_resolution", "semantic_state_transition"),
    "streaming_self_correction": ("premature_commit", "commit_gate"),
    "context_clone": ("state_preservation", "task_stack"),
    "negation_scope": ("constraint_scope", "semantic_state_transition"),
    "cancel_task": ("cancellation", "task_stack"),
    "ambiguous_reference": ("reference_resolution", "entity_resolver"),
    "context_area_resolution": ("reference_resolution", "entity_resolver"),
}


def failure_episode_from_evaluation(
    evaluation: DeltaEvaluation,
    stats: FailureStats,
) -> FailureEpisode | None:
    if evaluation.correct:
        return None
    if stats.trials < 1 or stats.failures < 1:
        raise ValueError("failure stats require at least one observed failure")

    family, component = _SCENARIO_COMPONENT.get(
        evaluation.turn.scenario_type,
        (evaluation.turn.scenario_type, "semantic_runtime"),
    )
    risk_level = str(evaluation.turn.safety.get("risk_level") or "low")
    risk = {"low": 0.2, "medium": 0.5, "high": 0.85}.get(risk_level, 0.4)
    if evaluation.turn.safety.get("must_not_execute"):
        risk = max(risk, 0.95)

    return FailureEpisode(
        failure_id=f"homeflow:{evaluation.turn.turn_id}",
        failure_class=family,
        symptom=";".join(evaluation.mismatches),
        affected_component=component,
        recurrence=stats.rate,
        risk=risk,
        reversibility=0.35 if risk >= 0.85 else 0.85,
        evidence_count=stats.failures,
        metadata={
            "source": "homeflow",
            "scenario_type": evaluation.turn.scenario_type,
            "conversation_id": evaluation.turn.conversation_id,
            "turn_id": evaluation.turn.turn_id,
            "utterance": evaluation.turn.utterance,
            "expected_op": str(evaluation.turn.operation),
            "observed_trials": str(stats.trials),
            "diagnostics": ",".join(evaluation.diagnostics),
        },
    )
