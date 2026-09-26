from __future__ import annotations

import json
import os

from ...benchmark import build_benchmark
from ...models import (
    ImprovementKind,
    ImprovementProposal,
    ImprovementReceipt,
    ProbeStage,
)
from .contracts import GEPAConfig, GEPAExperimentResult
from .dspy_bridge import (
    build_examples,
    build_feedback_metric,
    evaluate,
    history_cost,
    load_dspy,
    make_signature,
    split_adaptation,
)


def run_gepa_experiment(
    family: str,
    config: GEPAConfig,
    cases=None,
) -> GEPAExperimentResult:
    """Run real DSPy GEPA without exposing held-out cases to compile()."""
    dspy = load_dspy()
    cases = cases or build_benchmark()

    adapt = [
        c for c in cases if c.family == family and c.split == "adapt"
    ]
    heldout_cases = [
        c for c in cases if c.family == family and c.split == "heldout"
    ]
    regression_cases = [
        c
        for c in cases
        if c.family in {"normal_replace", "normal_single"}
        and c.split == "heldout"
    ]

    train_cases, val_cases = split_adaptation(adapt)
    trainset = build_examples(train_cases, dspy)
    valset = build_examples(val_cases, dspy)
    heldout = build_examples(heldout_cases, dspy)
    regression = build_examples(regression_cases, dspy)
    metric = build_feedback_metric(dspy)

    student_lm = dspy.LM(config.student_model, cache=config.cache)
    reflection_lm = dspy.LM(config.reflection_model, cache=config.cache)
    dspy.configure(lm=student_lm, track_usage=True)
    Signature = make_signature(dspy)

    baseline = dspy.Predict(Signature)
    baseline.set_lm(student_lm)
    validation_before, _ = evaluate(baseline, valset, metric)
    heldout_before, _ = evaluate(baseline, heldout, metric)
    regression_before, _ = evaluate(baseline, regression, metric)

    student_start = len(student_lm.history)
    reflection_start = len(reflection_lm.history)

    student = dspy.Predict(Signature)
    student.set_lm(student_lm)
    optimized = dspy.GEPA(
        metric=metric,
        reflection_lm=reflection_lm,
        max_metric_calls=config.max_metric_calls,
        num_threads=config.num_threads,
        track_stats=True,
        seed=config.seed,
    ).compile(student, trainset=trainset, valset=valset)

    compile_cost = history_cost(
        student_lm.history, student_start
    ) + history_cost(
        reflection_lm.history, reflection_start
    )

    validation_after, _ = evaluate(optimized, valset, metric)
    heldout_after, latency_ms = evaluate(optimized, heldout, metric)
    regression_after, _ = evaluate(optimized, regression, metric)

    instruction = str(optimized.signature.instructions or "")
    detailed = getattr(optimized, "detailed_results", None)
    metric_calls = (
        getattr(detailed, "total_metric_calls", None)
        if detailed is not None
        else None
    )
    regression_delta = regression_before - regression_after

    proposal = ImprovementProposal(
        kind=ImprovementKind.PROMPT,
        hypothesis=f"GEPA-reflected prompt for {family}",
        target_component=family,
        expected_quality_gain=validation_after - validation_before,
        context_tokens=(len(instruction) + 3) // 4,
        latency_ms=latency_ms,
        adaptation_cost_usd=compile_cost,
        regression_risk=max(0.0, regression_delta),
        reversible=True,
        details={
            "provider": "dspy.GEPA",
            "student_model": config.student_model,
            "reflection_model": config.reflection_model,
            "metric_calls": (
                str(metric_calls) if metric_calls is not None else "unknown"
            ),
        },
    )

    receipt = ImprovementReceipt(
        failure_id=family,
        proposal=proposal,
        probe_stage=ProbeStage.SHADOW,
        before_score=heldout_before,
        heldout_score=heldout_after,
        regression_delta=regression_delta,
        accepted=(
            heldout_after > heldout_before
            and regression_delta <= 0.02
        ),
        evidence=(
            f"train={len(trainset)}",
            f"validation={len(valset)}",
            f"heldout={len(heldout)}",
            f"metric_calls={metric_calls}",
            f"compile_cost_usd={compile_cost:.6f}",
        ),
    )

    return GEPAExperimentResult(
        family,
        instruction,
        proposal,
        receipt,
        validation_before,
        validation_after,
        heldout_before,
        heldout_after,
        regression_before,
        regression_after,
        metric_calls,
        compile_cost,
    )


def main() -> None:
    student = os.environ.get("STRATALOOP_STUDENT_MODEL")
    reflection = os.environ.get("STRATALOOP_REFLECTION_MODEL")
    family = os.environ.get(
        "STRATALOOP_GEPA_FAMILY",
        "correction_resolution",
    )

    if not student or not reflection:
        raise SystemExit(
            "Set STRATALOOP_STUDENT_MODEL and "
            "STRATALOOP_REFLECTION_MODEL; provider credentials "
            "stay in provider environment variables."
        )

    result = run_gepa_experiment(
        family,
        GEPAConfig(student, reflection),
    )
    print(
        json.dumps(
            {
                "family": result.family,
                "validation_before": result.validation_before,
                "validation_after": result.validation_after,
                "heldout_before": result.heldout_before,
                "heldout_after": result.heldout_after,
                "accepted": result.receipt.accepted,
                "regression_delta": result.receipt.regression_delta,
                "context_tokens": result.proposal.context_tokens,
                "latency_ms": result.proposal.latency_ms,
                "compile_cost_usd": result.compile_cost_usd,
                "metric_calls": result.metric_calls,
                "optimized_instruction": result.optimized_instruction,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
