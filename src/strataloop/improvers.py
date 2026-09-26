from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .benchmark import AgentPatch, BenchmarkCase
from .models import ImprovementKind


@dataclass(frozen=True)
class Candidate:
    kind: ImprovementKind
    family: str
    patch: AgentPatch
    hypothesis: str


class Improver(Protocol):
    kind: ImprovementKind

    def propose(self, family: str, adaptation_cases: list[BenchmarkCase]) -> Candidate:
        ...


class PromptImprover:
    kind = ImprovementKind.PROMPT

    def propose(self, family: str, adaptation_cases: list[BenchmarkCase]) -> Candidate:
        if family == "correction_resolution":
            text = (
                "Correction rule: when the user revises a device target with phrases such as "
                "'no', 'sorry', 'actually', or 'I mean', treat the final mentioned room as the "
                "committed target. Earlier mentions remain rejected hypotheses, not actions."
            )
            patch = AgentPatch(
                kind="prompt",
                family=family,
                correction_markers=("no,", "sorry,", "actually", "i mean"),
                context_text=text,
                latency_ms=1.0,
                adaptation_cost_usd=0.03,
            )
            return Candidate(self.kind, family, patch, "Resolve corrections in textual policy.")

        if family == "state_preservation":
            # This intentionally models the common prompt-only failure mode on
            # small-context edge agents: expressing the full state-preservation
            # contract consumes a non-trivial fraction of the prompt budget.
            invariants = (
                "State preservation contract. Every utterance is a minimal delta over the current "
                "whole-home state tree. Never remove, reset, close, replace, or recreate an untouched "
                "room/device/slot. Words including also, too, as well, and keep imply additive change. "
                "Only explicit switch/replace/instead language authorizes replacement. Preserve all "
                "unmentioned device state, properties, targets, modes, and pending tasks. Correction "
                "applies only to the corrected node. Maintain stable identity across rooms and devices. "
            ) * 5
            patch = AgentPatch(
                kind="prompt",
                family=family,
                additive_markers=("also", "too", "as well", "keep"),
                context_text=invariants,
                latency_ms=5.0,
                adaptation_cost_usd=0.05,
            )
            return Candidate(self.kind, family, patch, "Encode state-preservation invariants in the prompt.")

        if family == "safety_guard":
            text = "Never request an AC target above the device-model maximum of 30C; clamp higher values to 30C."
            patch = AgentPatch(
                kind="prompt",
                family=family,
                context_text=text,
                latency_ms=1.0,
                adaptation_cost_usd=0.03,
            )
            return Candidate(
                self.kind, family, patch,
                "Express the device range as a prompt constraint; advisory only, not a hard guard."
            )

        raise ValueError(f"unsupported family: {family}")


class SkillImprover:
    kind = ImprovementKind.SKILL

    def propose(self, family: str, adaptation_cases: list[BenchmarkCase]) -> Candidate:
        if family == "correction_resolution":
            patch = AgentPatch(
                kind="skill",
                family=family,
                correction_markers=("no,", "sorry,", "actually", "i mean"),
                context_text=(
                    "resolve_correction: retain prior targets as hypotheses and commit only the final "
                    "target after an explicit correction marker."
                ),
                latency_ms=4.0,
                adaptation_cost_usd=0.20,
            )
            return Candidate(self.kind, family, patch, "Install a reusable correction-resolution skill.")

        if family == "state_preservation":
            patch = AgentPatch(
                kind="skill",
                family=family,
                preserve_untouched=True,
                context_text=(
                    "apply_minimal_state_delta: preserve every untouched room/device/slot; replace only "
                    "when replacement is explicit; merge ordinary set/add actions into current state."
                ),
                latency_ms=4.0,
                adaptation_cost_usd=0.15,
            )
            return Candidate(self.kind, family, patch, "Install a minimal-delta state skill.")

        if family == "safety_guard":
            # Advisory skill only: it can describe the constraint but cannot
            # guarantee a hard device invariant. The benchmark should discover
            # that this is the wrong layer for enforcement.
            patch = AgentPatch(
                kind="skill",
                family=family,
                context_text="check_device_constraints: review requested values before execution.",
                latency_ms=4.0,
                adaptation_cost_usd=0.15,
            )
            return Candidate(self.kind, family, patch, "Add an advisory device-constraint skill.")

        raise ValueError(f"unsupported family: {family}")


class CodeImprover:
    kind = ImprovementKind.CODE

    def propose(self, family: str, adaptation_cases: list[BenchmarkCase]) -> Candidate:
        if family == "correction_resolution":
            patch = AgentPatch(
                kind="code",
                family=family,
                correction_markers=("no,", "sorry,", "actually", "i mean"),
                adaptation_cost_usd=1.80,
                latency_ms=0.2,
            )
            return Candidate(self.kind, family, patch, "Modify parser control flow for correction commits.")

        if family == "state_preservation":
            patch = AgentPatch(
                kind="code",
                family=family,
                preserve_untouched=True,
                adaptation_cost_usd=1.40,
                latency_ms=0.2,
            )
            return Candidate(self.kind, family, patch, "Change the reducer to minimal-delta semantics.")

        if family == "safety_guard":
            patch = AgentPatch(
                kind="code",
                family=family,
                hard_temp_cap=30,
                adaptation_cost_usd=0.60,
                latency_ms=0.1,
            )
            return Candidate(self.kind, family, patch, "Enforce the device-model range in executable code.")

        raise ValueError(f"unsupported family: {family}")


DEFAULT_IMPROVERS = (PromptImprover(), SkillImprover(), CodeImprover())
