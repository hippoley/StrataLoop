from __future__ import annotations

import importlib
import json
import time
from typing import Any, Iterable

from ...benchmark import ACState, BenchmarkCase, HomeState
from .contracts import (
    GEPAUnavailableError,
    coerce_bool,
    coerce_int,
    normalize_room,
    score_state_prediction,
    serialize_state,
    target_from_case,
)


def load_dspy() -> Any:
    try:
        return importlib.import_module("dspy")
    except ModuleNotFoundError as exc:
        raise GEPAUnavailableError(
            "Install the optional runtime with `pip install -e '.[gepa]'`."
        ) from exc


def build_examples(
    cases: Iterable[BenchmarkCase], dspy: Any | None = None
) -> list[Any]:
    dspy = dspy or load_dspy()
    output = []
    for case in cases:
        target = target_from_case(case)
        output.append(
            dspy.Example(
                case_id=case.case_id,
                utterance=case.utterance,
                current_state=serialize_state(case.initial),
                target_room=target.target_room,
                preserve_untouched=target.preserve_untouched,
                target_temp=target.target_temp,
            ).with_inputs("utterance", "current_state")
        )
    return output


def example_to_case(example: Any) -> BenchmarkCase:
    data = json.loads(example.current_state)
    initial = HomeState(
        {r: ACState(bool(v["on"]), int(v["temp"])) for r, v in data.items()}
    )
    target_room = normalize_room(example.target_room)
    expected = dict(initial.devices)
    if not coerce_bool(example.preserve_untouched):
        expected = {r: ACState(False, s.temp) for r, s in initial.devices.items()}
    expected[target_room] = ACState(True, coerce_int(example.target_temp))
    return BenchmarkCase(
        str(getattr(example, "case_id", "dspy-example")),
        "dspy",
        "dspy",
        str(example.utterance),
        initial,
        HomeState(expected),
    )


def build_feedback_metric(dspy: Any | None = None):
    dspy = dspy or load_dspy()

    def metric(gold, pred, trace=None, pred_name=None, pred_trace=None):
        score, feedback = score_state_prediction(
            example_to_case(gold),
            target_room=getattr(pred, "target_room", ""),
            preserve_untouched=getattr(pred, "preserve_untouched", False),
            target_temp=getattr(pred, "target_temp", -1),
        )
        return dspy.Prediction(score=score, feedback=feedback)

    return metric


def make_signature(dspy: Any):
    class StateDeltaPolicy(dspy.Signature):
        """Interpret a home-control utterance as a minimal state-tree delta."""

        utterance: str = dspy.InputField(desc="Current user utterance")
        current_state: str = dspy.InputField(
            desc="Current whole-home state as compact JSON"
        )
        target_room: str = dspy.OutputField(
            desc="Committed room id, e.g. bedroom"
        )
        preserve_untouched: bool = dspy.OutputField(
            desc="Whether unmentioned device state stays unchanged"
        )
        target_temp: int = dspy.OutputField(
            desc="Safe requested AC target temperature"
        )

    return StateDeltaPolicy


def evaluate(program: Any, examples: Iterable[Any], metric) -> tuple[float, float]:
    examples = tuple(examples)
    if not examples:
        return 0.0, 0.0
    start = time.perf_counter()
    score = 0.0
    for example in examples:
        prediction = program(**example.inputs())
        score += float(metric(example, prediction).score)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return score / len(examples), elapsed_ms / len(examples)


def history_cost(history: list[dict[str, Any]], start: int) -> float:
    return sum(
        float(item.get("cost") or 0.0)
        for item in history[start:]
        if isinstance(item.get("cost"), (int, float))
    )


def split_adaptation(
    cases: list[BenchmarkCase],
) -> tuple[list[BenchmarkCase], list[BenchmarkCase]]:
    if len(cases) < 4:
        raise ValueError("GEPA requires at least four adaptation cases")
    split = min(max(1, int(len(cases) * 0.8)), len(cases) - 1)
    return cases[:split], cases[split:]
