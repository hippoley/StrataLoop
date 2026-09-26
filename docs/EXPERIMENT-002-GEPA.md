# Experiment 002 — Real GEPA adapter boundary

## Goal

Replace the synthetic assumption that a prompt improver is hand-written with a real external optimizer boundary while keeping StrataLoop's evaluator, held-out policy, resource accounting, and receipt format unchanged.

The first external provider is DSPy GEPA.

## What is implemented

- optional dependency: `pip install -e '.[gepa]'`
- deterministic conversion from StrataLoop `BenchmarkCase` to DSPy `Example`
- typed DSPy state-delta signature
- GEPA feedback metric returning `dspy.Prediction(score=..., feedback=...)`
- internal 80/20 adaptation train/validation split
- strict held-out isolation: held-out examples never enter `GEPA.compile()`
- baseline vs optimized validation, held-out, and regression evaluation
- optimized instruction extraction
- LM-history compile cost accounting when providers expose cost metadata
- measured inference latency
- conversion into StrataLoop `ImprovementProposal` and `ImprovementReceipt`
- CI contract test against the real DSPy package

## Why this matters

StrataLoop should not contain provider-specific scoring logic. GEPA is allowed to search for a better prompt, but the resulting artifact is judged using the same evidence contract as every other learning mechanism.

The external optimizer can therefore lose. A GEPA result is accepted only when held-out score improves and regression stays within the current tolerance.

## Running a real optimization

Install the optional runtime:

```bash
pip install -e '.[gepa]'
```

Configure model identifiers through environment variables:

```bash
export STRATALOOP_STUDENT_MODEL='<dspy model id>'
export STRATALOOP_REFLECTION_MODEL='<dspy model id>'
export STRATALOOP_GEPA_FAMILY='correction_resolution'
python -m strataloop.adapters.gepa.runner
```

Provider credentials remain in the provider environment expected by DSPy/LiteLLM. StrataLoop does not accept, persist, or print them.

## Current evidence status

The adapter contract and pure transformation logic are implemented and locally tested. CI installs the real DSPy package and tests the `Example` / `Prediction(score, feedback)` integration contract.

A real GEPA optimization run still requires a configured model provider. Until that run exists, this experiment does **not** claim GEPA improved StrataLoop's benchmark.

## Success criterion for the next Reality Delta

Run GEPA against one failure family and publish a receipt containing:

- validation before / after
- held-out before / after
- regression delta
- optimized prompt context size
- measured inference latency
- compile cost exposed by the provider
- GEPA metric-call count
- accepted / rejected decision

The valuable result is not necessarily a win. If a real GEPA prompt loses to the current Skill or Code candidate under an edge budget, that is evidence for the learning-router thesis rather than a failed experiment.
