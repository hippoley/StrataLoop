from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from ..models import FailureEpisode
from .homeflow import (
    DeltaEvaluation,
    FailureStats,
    HomeFlowTurn,
    evaluate_delta,
    failure_episode_from_evaluation,
    iter_homeflow_jsonl,
)


@dataclass(frozen=True)
class HomeFlowEvaluationReport:
    turns: int
    predictions: int
    missing_predictions: int
    correct: int
    failures: int
    scenario_trials: Mapping[str, int]
    scenario_failures: Mapping[str, int]
    mismatch_counts: Mapping[str, int]
    diagnostic_counts: Mapping[str, int]

    @property
    def accuracy(self) -> float:
        return self.correct / self.turns if self.turns else 0.0

    @property
    def scenario_accuracy(self) -> Mapping[str, float]:
        return {
            scenario: (
                (trials - self.scenario_failures.get(scenario, 0)) / trials
                if trials else 0.0
            )
            for scenario, trials in self.scenario_trials.items()
        }


@dataclass(frozen=True)
class HomeFlowEvaluationResult:
    report: HomeFlowEvaluationReport
    episodes: tuple[FailureEpisode, ...]


def load_prediction_jsonl(path: str | Path) -> dict[str, Mapping[str, Any]]:
    """Load model/runtime outputs keyed by turn_id.

    Accepted row contract:
      {"turn_id": "...", "actual_delta": {...}}
    or
      {"turn_id": "...", "predicted_delta": {...}}
    or the NLUSLOT batch form
      {"id": "...", "predicted_delta": {...}}

    `target_delta` is intentionally not accepted: callers must make the
    distinction between oracle targets and observed predictions explicit.
    """
    predictions: dict[str, Mapping[str, Any]] = {}
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            raw = json.loads(line)
            turn_id = raw.get("turn_id") or raw.get("id")
            if not turn_id:
                raise ValueError(
                    f"prediction line {line_number} missing turn_id/id"
                )
            if "actual_delta" in raw:
                delta = raw["actual_delta"]
            elif "predicted_delta" in raw:
                delta = raw["predicted_delta"]
            else:
                raise ValueError(
                    f"prediction line {line_number} must contain "
                    "actual_delta or predicted_delta"
                )
            if turn_id in predictions:
                raise ValueError(f"duplicate prediction for turn_id={turn_id}")
            predictions[str(turn_id)] = delta or {}
    return predictions


def evaluate_homeflow_predictions(
    targets: list[HomeFlowTurn],
    predictions: Mapping[str, Mapping[str, Any]],
) -> HomeFlowEvaluationResult:
    outcomes: list[DeltaEvaluation] = []
    scenario_trials: Counter[str] = Counter()
    scenario_failures: Counter[str] = Counter()
    mismatch_counts: Counter[str] = Counter()
    diagnostic_counts: Counter[str] = Counter()
    missing = 0

    for turn in targets:
        scenario_trials[turn.scenario_type] += 1
        actual = predictions.get(turn.turn_id)
        if actual is None:
            missing += 1
            actual = {}
        outcome = evaluate_delta(turn, actual)
        outcomes.append(outcome)
        if not outcome.correct:
            scenario_failures[turn.scenario_type] += 1
            mismatch_counts.update(outcome.mismatches)
        diagnostic_counts.update(outcome.diagnostics)

    episodes: list[FailureEpisode] = []
    for outcome in outcomes:
        if outcome.correct:
            continue
        stats = FailureStats(
            trials=scenario_trials[outcome.turn.scenario_type],
            failures=scenario_failures[outcome.turn.scenario_type],
        )
        episode = failure_episode_from_evaluation(outcome, stats)
        if episode is not None:
            metadata = dict(episode.metadata)
            metadata["prediction_missing"] = str(
                outcome.turn.turn_id not in predictions
            ).lower()
            episode = FailureEpisode(
                failure_id=episode.failure_id,
                failure_class=episode.failure_class,
                symptom=episode.symptom,
                affected_component=episode.affected_component,
                recurrence=episode.recurrence,
                risk=episode.risk,
                reversibility=episode.reversibility,
                requires_external_knowledge=episode.requires_external_knowledge,
                requires_long_horizon_credit=episode.requires_long_horizon_credit,
                evidence_count=episode.evidence_count,
                metadata=metadata,
            )
            episodes.append(episode)

    correct = sum(outcome.correct for outcome in outcomes)
    report = HomeFlowEvaluationReport(
        turns=len(targets),
        predictions=len(predictions),
        missing_predictions=missing,
        correct=correct,
        failures=len(outcomes) - correct,
        scenario_trials=dict(scenario_trials),
        scenario_failures=dict(scenario_failures),
        mismatch_counts=dict(mismatch_counts),
        diagnostic_counts=dict(diagnostic_counts),
    )
    return HomeFlowEvaluationResult(report, tuple(episodes))


def evaluate_homeflow_jsonl(
    target_path: str | Path,
    prediction_path: str | Path,
) -> HomeFlowEvaluationResult:
    return evaluate_homeflow_predictions(
        list(iter_homeflow_jsonl(target_path)),
        load_prediction_jsonl(prediction_path),
    )
