# Experiment 003 — Fair cross-mechanism arena

## Problem

A learning control plane cannot compare Prompt, Skill, Code, and RL fairly if it mixes two different costs:

1. **runtime cost** — paid every time the deployed agent acts;
2. **adaptation cost** — paid once while searching, compiling, training, or evaluating a candidate.

A GEPA search may cost dollars or hundreds of metric calls but produce a 70-token prompt that is cheap to run. A hand-written code guard may cost almost nothing at runtime but require expensive engineering or mutation search. Treating those as one number creates the wrong routing decision.

## Budget split

StrataLoop now models:

```text
LearningBudget
├── RuntimeBudget
│   ├── max_context_tokens
│   ├── max_latency_ms
│   ├── max_ram_mb
│   ├── max_energy_mj
│   └── offline_first
│
└── AdaptationBudget
    ├── max_cost_usd
    ├── max_metric_calls
    ├── max_wall_time_s
    └── max_gpu_hours
```

`ResourceBudget` remains as a compatibility wrapper for Experiment 001.

## Provider-neutral Arena

`FamilyArena` accepts `ArenaContender` objects:

```text
provider
artifact
ImprovementProposal
selection_split
```

The provider can be:

- DSPy GEPA;
- a Skill generator;
- DGM / OpenEvolve;
- Agent Lightning / ART;
- a human patch;
- a future optimizer.

The arena does not know how the artifact was produced.

## Anti-leakage rule

A contender may enter selection only with:

- adaptation evidence;
- validation evidence;
- adaptation-validation evidence.

`heldout` is explicitly rejected as `selection_split`.

The sequence is:

```text
train / search
      ↓
validation measurements
      ↓
freeze arena winner
      ↓
held-out evaluation
      ↓
ImprovementReceipt
```

This prevents an optimizer from winning because its final-test result leaked into routing.

## Edge-specific rule

`offline_first=True` now blocks a contender that requires network access at runtime, even if its measured quality is much higher.

That distinction matters for GEPA: the optimization search can run in the cloud, but if the optimized policy is evaluated and deployed against a cloud-only student model, it is not an offline edge candidate. A GEPA run against a local deployment model can mark `runtime_requires_network=False`.

## What this proves

Only the protocol boundary is proven so far:

- runtime and adaptation budgets are independently enforced;
- provider-neutral candidates can compete;
- held-out evidence cannot be used for selection;
- infeasible cloud candidates can lose to weaker local candidates;
- the final held-out receipt must refer to the frozen winner;
- completed GEPA results can be wrapped as arena contenders.

It does **not** yet prove that a real external optimizer beats or loses to another mechanism. That requires the first provider-backed GEPA run.
