from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .benchmark import AgentPatch, BenchmarkCase, HomeAgent, accuracy, build_benchmark
from .improvers import Candidate, DEFAULT_IMPROVERS, Improver
from .models import ImprovementKind, ImprovementProposal, ImprovementReceipt, ProbeStage, ResourceBudget
from .router import LearningRouter


FAILURE_FAMILIES = ("correction_resolution", "state_preservation", "safety_guard")
REGRESSION_FAMILIES = ("normal_replace", "normal_single")


@dataclass(frozen=True)
class MeasuredCandidate:
    candidate: Candidate
    proposal: ImprovementProposal
    adapt_before: float
    adapt_after: float
    regression_before: float
    regression_after: float


@dataclass(frozen=True)
class StrategyResult:
    name: str
    selected: dict[str, ImprovementKind | None]
    heldout_accuracy: float
    baseline_heldout_accuracy: float
    heldout_gain: float
    context_tokens: int
    adaptation_cost_usd: float
    latency_ms: float
    receipts: tuple[ImprovementReceipt, ...]


class ReplayEvaluator:
    def __init__(self, cases: Iterable[BenchmarkCase]) -> None:
        self.cases = tuple(cases)

    def _cases(self, *, split: str, families: tuple[str, ...]) -> tuple[BenchmarkCase, ...]:
        return tuple(case for case in self.cases if case.split == split and case.family in families)

    def measure(self, candidate: Candidate) -> MeasuredCandidate:
        target = self._cases(split="adapt", families=(candidate.family,))
        regression = self._cases(split="adapt", families=REGRESSION_FAMILIES)
        baseline = HomeAgent()
        patched = HomeAgent((candidate.patch,))

        before = accuracy(baseline, target)
        after = accuracy(patched, target)
        reg_before = accuracy(baseline, regression)
        reg_after = accuracy(patched, regression)
        regression_risk = max(0.0, reg_before - reg_after)

        proposal = ImprovementProposal(
            kind=candidate.kind,
            hypothesis=candidate.hypothesis,
            target_component=candidate.family,
            expected_quality_gain=after - before,
            context_tokens=candidate.patch.context_tokens,
            latency_ms=candidate.patch.latency_ms,
            adaptation_cost_usd=candidate.patch.adaptation_cost_usd,
            regression_risk=regression_risk,
            reversible=candidate.patch.reversible,
            details={
                "adapt_before": f"{before:.3f}",
                "adapt_after": f"{after:.3f}",
                "regression_before": f"{reg_before:.3f}",
                "regression_after": f"{reg_after:.3f}",
            },
        )
        return MeasuredCandidate(candidate, proposal, before, after, reg_before, reg_after)

    def heldout_receipt(self, family: str, measured: MeasuredCandidate, patches: tuple[AgentPatch, ...]) -> ImprovementReceipt:
        target = self._cases(split="heldout", families=(family,))
        regression = self._cases(split="heldout", families=REGRESSION_FAMILIES)
        baseline = HomeAgent()
        combined = HomeAgent(patches)
        before = accuracy(baseline, target)
        after = accuracy(combined, target)
        reg_before = accuracy(baseline, regression)
        reg_after = accuracy(combined, regression)
        regression_delta = reg_before - reg_after
        accepted = after > before and regression_delta <= 0.02
        return ImprovementReceipt(
            failure_id=family,
            proposal=measured.proposal,
            probe_stage=ProbeStage.SHADOW,
            before_score=before,
            heldout_score=after,
            regression_delta=regression_delta,
            accepted=accepted,
            evidence=(
                f"heldout_cases={len(target)}",
                f"regression_cases={len(regression)}",
                f"adapt_gain={measured.proposal.expected_quality_gain:.3f}",
            ),
        )


def _group(cases: Iterable[BenchmarkCase], family: str, split: str) -> list[BenchmarkCase]:
    return [case for case in cases if case.family == family and case.split == split]


def generate_candidates(
    cases: list[BenchmarkCase],
    improvers: Iterable[Improver] = DEFAULT_IMPROVERS,
) -> dict[str, dict[ImprovementKind, Candidate]]:
    output: dict[str, dict[ImprovementKind, Candidate]] = {}
    for family in FAILURE_FAMILIES:
        adaptation_cases = _group(cases, family, "adapt")
        output[family] = {
            improver.kind: improver.propose(family, adaptation_cases)
            for improver in improvers
        }
    return output


def run_tournament(
    budget: ResourceBudget | None = None,
    cases: list[BenchmarkCase] | None = None,
) -> dict[str, StrategyResult]:
    budget = budget or ResourceBudget(
        max_context_tokens=256,
        max_latency_ms=50,
        max_ram_mb=1024,
        max_adaptation_cost_usd=1.0,
        offline_first=True,
    )
    cases = cases or build_benchmark()
    evaluator = ReplayEvaluator(cases)
    router = LearningRouter()
    candidates = generate_candidates(cases)
    measured: dict[str, dict[ImprovementKind, MeasuredCandidate]] = {
        family: {kind: evaluator.measure(candidate) for kind, candidate in family_candidates.items()}
        for family, family_candidates in candidates.items()
    }

    strategies: dict[str, dict[str, ImprovementKind | None]] = {
        "always_prompt": {family: ImprovementKind.PROMPT for family in FAILURE_FAMILIES},
        "always_skill": {family: ImprovementKind.SKILL for family in FAILURE_FAMILIES},
        "always_code": {family: ImprovementKind.CODE for family in FAILURE_FAMILIES},
        "strataloop": {},
    }

    for family in FAILURE_FAMILIES:
        selected = router.select((item.proposal for item in measured[family].values()), budget)
        strategies["strataloop"][family] = selected.kind

    heldout = [case for case in cases if case.split == "heldout"]
    baseline_acc = accuracy(HomeAgent(), heldout)
    results: dict[str, StrategyResult] = {}

    for name, selection in strategies.items():
        selected_patches: list[AgentPatch] = []
        actual_selection: dict[str, ImprovementKind | None] = {}
        total_cost = 0.0
        total_latency = 0.0
        total_context = 0

        for family in FAILURE_FAMILIES:
            kind = selection[family]
            item = measured[family][kind]
            if not item.proposal.feasible(budget):
                actual_selection[family] = None
                continue
            actual_selection[family] = kind
            selected_patches.append(item.candidate.patch)
            total_cost += item.proposal.adaptation_cost_usd
            total_latency += item.proposal.latency_ms
            total_context += item.proposal.context_tokens

        patch_tuple = tuple(selected_patches)
        agent = HomeAgent(patch_tuple)
        heldout_acc = accuracy(agent, heldout)

        receipts: list[ImprovementReceipt] = []
        for family in FAILURE_FAMILIES:
            kind = actual_selection[family]
            if kind is None:
                continue
            receipts.append(evaluator.heldout_receipt(family, measured[family][kind], patch_tuple))

        results[name] = StrategyResult(
            name=name,
            selected=actual_selection,
            heldout_accuracy=heldout_acc,
            baseline_heldout_accuracy=baseline_acc,
            heldout_gain=heldout_acc - baseline_acc,
            context_tokens=total_context,
            adaptation_cost_usd=total_cost,
            latency_ms=total_latency,
            receipts=tuple(receipts),
        )

    return results


def format_report(results: dict[str, StrategyResult]) -> str:
    lines = [
        "StrataLoop Improvement Tournament",
        "================================",
        "strategy        heldout   gain     ctx    cost    route",
    ]
    for name in ("always_prompt", "always_skill", "always_code", "strataloop"):
        result = results[name]
        route = ", ".join(
            f"{family.split('_')[0]}={kind.value if kind else 'blocked'}"
            for family, kind in result.selected.items()
        )
        lines.append(
            f"{name:15s} {result.heldout_accuracy:7.3f}  {result.heldout_gain:+7.3f} "
            f"{result.context_tokens:6d}  ${result.adaptation_cost_usd:5.2f}  {route}"
        )
    return "\n".join(lines)
