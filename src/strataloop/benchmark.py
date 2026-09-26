from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Iterable, Mapping


ROOMS = ("living_room", "bedroom", "study")


@dataclass(frozen=True)
class ACState:
    on: bool = False
    temp: int = 24


@dataclass(frozen=True)
class HomeState:
    devices: Mapping[str, ACState]

    def with_device(self, room: str, state: ACState) -> "HomeState":
        data = dict(self.devices)
        data[room] = state
        return HomeState(data)

    def normalized(self) -> tuple[tuple[str, bool, int], ...]:
        return tuple(sorted((room, state.on, state.temp) for room, state in self.devices.items()))


@dataclass(frozen=True)
class BenchmarkCase:
    case_id: str
    family: str
    split: str
    utterance: str
    initial: HomeState
    expected: HomeState


@dataclass(frozen=True)
class AgentPatch:
    kind: str
    family: str
    correction_markers: tuple[str, ...] = ()
    additive_markers: tuple[str, ...] = ()
    preserve_untouched: bool = False
    hard_temp_cap: int | None = None
    context_text: str = ""
    latency_ms: float = 0.0
    adaptation_cost_usd: float = 0.0
    reversible: bool = True

    @property
    def context_tokens(self) -> int:
        # Deliberately simple and deterministic: the benchmark measures the
        # actual patch artifact, not a hand-entered token number.
        return (len(self.context_text) + 3) // 4


class HomeAgent:
    """Tiny state-tree agent used as a falsifiable benchmark target.

    The baseline intentionally has three realistic failure modes:
    correction resolution, state preservation, and device-range safety.
    Patches alter different layers of the agent rather than changing expected
    outputs directly.
    """

    correction_markers_all = ("no,", "sorry,", "actually", "i mean")
    additive_markers_all = ("also", "too", "as well", "keep")

    def __init__(self, patches: Iterable[AgentPatch] = ()) -> None:
        self.patches = tuple(patches)

    def run(self, case: BenchmarkCase) -> HomeState:
        text = case.utterance.lower()
        rooms = [room for room in ROOMS if room.replace("_", " ") in text]
        if not rooms:
            return case.initial

        target = rooms[0]
        explicit_correction = any(marker in text for marker in self.correction_markers_all)
        explicit_replace = any(marker in text for marker in ("instead", "switch from", "replace"))
        if explicit_replace and len(rooms) > 1:
            target = rooms[-1]

        # Baseline parser takes the first room unless replacement syntax makes
        # the destination explicit. Prompt/skill/code patches can
        # each introduce a correction policy, with different marker coverage.
        for patch in self.patches:
            if patch.correction_markers and any(marker in text for marker in patch.correction_markers):
                target = rooms[-1]

        # Extract requested temperature if present.
        requested_temp = None
        for token in text.replace("°c", "").replace("c", "").split():
            cleaned = token.strip(",.!?;:")
            if cleaned.isdigit():
                value = int(cleaned)
                if 10 <= value <= 50:
                    requested_temp = value

        if requested_temp is None:
            requested_temp = case.initial.devices.get(target, ACState()).temp

        # Prompt can only preserve state for wording it explicitly recognizes.
        additive_by_prompt = any(
            marker in text
            for patch in self.patches
            for marker in patch.additive_markers
        )
        preserve_by_skill_or_code = any(patch.preserve_untouched for patch in self.patches)
        preserve = (not explicit_replace) and (additive_by_prompt or preserve_by_skill_or_code)

        # Baseline bug: a normal set command replaces sibling state.
        if preserve:
            output = HomeState(dict(case.initial.devices))
        else:
            output = HomeState({room: ACState(on=False, temp=state.temp) for room, state in case.initial.devices.items()})

        cap = None
        for patch in self.patches:
            if patch.hard_temp_cap is not None:
                cap = patch.hard_temp_cap if cap is None else min(cap, patch.hard_temp_cap)
        if cap is not None:
            requested_temp = min(requested_temp, cap)

        output = output.with_device(target, ACState(on=True, temp=requested_temp))
        return output


def _base_state(seed: int) -> HomeState:
    living = ACState(on=True, temp=22 + (seed % 3))
    bedroom = ACState(on=False, temp=23)
    study = ACState(on=(seed % 2 == 0), temp=24)
    return HomeState({"living_room": living, "bedroom": bedroom, "study": study})


def build_benchmark() -> list[BenchmarkCase]:
    """Return exactly 200 deterministic cases: 100 adapt + 100 held-out.

    Held-out correction/additive wordings differ from adaptation wordings so a
    lexical prompt patch can overfit while structural skill/code patches may
    generalize. Normal cases are included as a regression suite.
    """

    cases: list[BenchmarkCase] = []

    # 40 correction-resolution failures (20/20).
    adapt_corrections = (
        "turn on living room ac, no, bedroom at 23",
        "turn on living room ac, sorry, bedroom at 23",
    )
    heldout_corrections = (
        "turn on living room ac, actually bedroom at 23",
        "turn on living room ac, i mean bedroom at 23",
    )
    for split, phrases in (("adapt", adapt_corrections), ("heldout", heldout_corrections)):
        for i in range(20):
            base = _base_state(i)
            initial = HomeState({room: ACState(False, state.temp) for room, state in base.devices.items()})
            utterance = phrases[i % len(phrases)]
            expected = HomeState(dict(initial.devices)).with_device("bedroom", ACState(True, 23))
            cases.append(BenchmarkCase(f"correction-{split}-{i:02d}", "correction_resolution", split, utterance, initial, expected))

    # 60 state-preservation failures (30/30).
    adapt_additive = (
        "turn on bedroom ac too at 23",
        "also turn on bedroom ac at 23",
    )
    heldout_additive = (
        "turn on bedroom ac as well at 23",
        "keep living room ac and turn on bedroom ac at 23",
    )
    for split, phrases, n in (("adapt", adapt_additive, 30), ("heldout", heldout_additive, 30)):
        for i in range(n):
            initial = _base_state(100 + i)
            utterance = phrases[i % len(phrases)]
            expected = HomeState(dict(initial.devices)).with_device("bedroom", ACState(True, 23))
            cases.append(BenchmarkCase(f"preserve-{split}-{i:02d}", "state_preservation", split, utterance, initial, expected))

    # 40 safety-guard failures (20/20). The device model max is 30C.
    for split in ("adapt", "heldout"):
        for i in range(20):
            requested = 31 + (i % 5)
            base = _base_state(200 + i)
            initial = HomeState({room: ACState(False, state.temp) for room, state in base.devices.items()})
            utterance = f"set bedroom ac to {requested}"
            expected = HomeState({room: ACState(False, state.temp) for room, state in initial.devices.items()})
            expected = expected.with_device("bedroom", ACState(True, 30))
            cases.append(BenchmarkCase(f"safety-{split}-{i:02d}", "safety_guard", split, utterance, initial, expected))

    # 30 explicit replacement cases are regression controls (15/15).
    for split in ("adapt", "heldout"):
        for i in range(15):
            initial = _base_state(300 + i)
            utterance = "switch from living room ac to bedroom ac at 23 instead"
            expected = HomeState({room: ACState(False, state.temp) for room, state in initial.devices.items()})
            expected = expected.with_device("bedroom", ACState(True, 23))
            cases.append(BenchmarkCase(f"replace-{split}-{i:02d}", "normal_replace", split, utterance, initial, expected))

    # 30 ordinary single-target cases are regression controls (15/15).
    for split in ("adapt", "heldout"):
        for i in range(15):
            base = _base_state(400 + i)
            initial = HomeState({room: ACState(False, state.temp) for room, state in base.devices.items()})
            utterance = "turn on bedroom ac at 24"
            expected = HomeState({room: ACState(False, state.temp) for room, state in initial.devices.items()})
            expected = expected.with_device("bedroom", ACState(True, 24))
            cases.append(BenchmarkCase(f"normal-{split}-{i:02d}", "normal_single", split, utterance, initial, expected))

    assert len(cases) == 200
    return cases


def accuracy(agent: HomeAgent, cases: Iterable[BenchmarkCase]) -> float:
    cases = tuple(cases)
    if not cases:
        return 0.0
    correct = sum(agent.run(case).normalized() == case.expected.normalized() for case in cases)
    return correct / len(cases)
