# Reality-first roadmap

## M0 — Executable thesis ✅

- typed failure/proposal/receipt IR
- deterministic baseline learning router
- resource-aware proposal utility
- temporal habit confidence decay
- staged playable-probe authority
- one runnable home-state example

## M1 — First falsifiable tournament ✅ prototype

Implemented in `strataloop.tournament`:

- 200 deterministic state-tree cases
- 100 adaptation / 100 held-out split
- executable prompt / skill / code patches
- shared replay evaluator
- regression controls
- hard edge budget feasibility
- `ImprovementReceipt` generation
- always-prompt / always-skill / always-code baselines
- mixed StrataLoop strategy

Current held-out result: **0.85 StrataLoop vs 0.65 best single-mechanism baseline**.

This is synthetic evidence, not production validation. See `docs/EXPERIMENT-001.md`.

## M2 — First external/real adapter 🟡

DSPy GEPA adapter boundary is now implemented:

- optional `strataloop[gepa]` dependency
- real DSPy `Example` conversion
- typed DSPy state-delta signature
- GEPA feedback metric with textual failure feedback
- strict train / validation / held-out separation
- optimized instruction extraction
- provider-reported compile-cost accounting
- measured inference latency
- conversion back to StrataLoop `ImprovementProposal` / `ImprovementReceipt`
- CI contract test against the real DSPy package

Still required to close M2:

- run GEPA with a configured model provider
- publish the real receipt
- compare the real GEPA Prompt proposal against Skill / Code under the same budget
- accept or reject it from measured evidence

See `docs/EXPERIMENT-002-GEPA.md`.

## M3 — Real trajectory ingestion

Feed a real multi-room/multi-device state-tree agent trace into `FailureEpisode` extraction.

First target families:

- ADD vs REPLACE
- correction / negation
- reference resolution
- untouched-state preservation

Success criterion: no benchmark case is manually authored for at least one failure family.

## M4 — Edge measurements

Replace estimated resource fields with measurements on a target edge runtime:

- context tokens
- TTFT / end-to-end latency
- peak RAM / KV cache
- energy where available
- offline availability

## M5 — Temporal habit probe

Run a real or high-fidelity long-lived environment:

- observe habit candidate
- shadow predictions
- suggestion probes
- reversible actuation
- confidence update and decay

## M6 — Slow-loop learning

Only after repeated evidence exists:

- export training slices
- Agent Lightning / ART / Prime-RL adapter
- compare skill vs weight distillation
- retire context-heavy skills when weights absorb the capability
