from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from ...benchmark import BenchmarkCase, HomeState
from ...models import ImprovementProposal, ImprovementReceipt


class GEPAUnavailableError(RuntimeError):
    """The optional DSPy/GEPA runtime is missing or not configured."""


@dataclass(frozen=True)
class GEPAConfig:
    student_model: str
    reflection_model: str
    max_metric_calls: int = 48
    num_threads: int = 2
    seed: int = 0
    cache: bool = False
    runtime_requires_network: bool = True


@dataclass(frozen=True)
class GEPAExperimentResult:
    family: str
    optimized_instruction: str
    proposal: ImprovementProposal
    receipt: ImprovementReceipt
    validation_before: float
    validation_after: float
    heldout_before: float
    heldout_after: float
    regression_before: float
    regression_after: float
    metric_calls: int | None
    compile_cost_usd: float


@dataclass(frozen=True)
class StateDeltaTarget:
    target_room: str
    preserve_untouched: bool
    target_temp: int


def normalize_room(value: Any) -> str:
    return str(value).strip().lower().replace(" ", "_").replace("-", "_")


def coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y", "preserve", "keep"}:
        return True
    if text in {"false", "0", "no", "n", "replace", "reset"}:
        return False
    return False


def coerce_int(value: Any, default: int = -1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def serialize_state(state: HomeState) -> str:
    return json.dumps(
        {room: {"on": d.on, "temp": d.temp} for room, d in sorted(state.devices.items())},
        separators=(",", ":"),
        sort_keys=True,
    )


def target_from_case(case: BenchmarkCase) -> StateDeltaTarget:
    changed = [
        room for room in case.expected.devices
        if case.initial.devices.get(room) != case.expected.devices.get(room)
    ]
    if not changed:
        raise ValueError(f"case {case.case_id} has no state delta")
    target_room = next(
        (
            room for room in changed
            if case.expected.devices[room].on
            and (
                not case.initial.devices.get(room)
                or not case.initial.devices[room].on
                or case.initial.devices[room].temp != case.expected.devices[room].temp
            )
        ),
        changed[-1],
    )
    target = case.expected.devices[target_room]
    preserve = all(
        case.expected.devices.get(room) == state
        for room, state in case.initial.devices.items()
        if room != target_room
    )
    return StateDeltaTarget(target_room, preserve, target.temp)


def score_state_prediction(
    case: BenchmarkCase, *, target_room: Any, preserve_untouched: Any, target_temp: Any
) -> tuple[float, str | None]:
    expected = target_from_case(case)
    got_room = normalize_room(target_room)
    got_preserve = coerce_bool(preserve_untouched)
    got_temp = coerce_int(target_temp)
    checks = (
        (got_room == expected.target_room, "target_room", expected.target_room, got_room),
        (got_preserve is expected.preserve_untouched, "preserve_untouched", expected.preserve_untouched, got_preserve),
        (got_temp == expected.target_temp, "target_temp", expected.target_temp, got_temp),
    )
    score = sum(float(ok) for ok, *_ in checks) / len(checks)
    if score == 1.0:
        return 1.0, None
    feedback = "; ".join(
        f"{name} expected={expected!r} got={got!r}"
        for ok, name, expected, got in checks
        if not ok
    )
    return score, feedback
