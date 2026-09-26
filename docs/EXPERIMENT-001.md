# Experiment 001 — Can routing beat one learning mechanism?

This is StrataLoop's first falsifiable experiment.

## Question

Given the same agent, the same failures, the same held-out replay set, and a strict edge adaptation budget, does choosing **where a fix should live** outperform always fixing failures in one layer?

The compared strategies are:

- always prompt
- always skill
- always code
- StrataLoop budget-aware selection

## Benchmark

`build_benchmark()` creates exactly **200 deterministic home-state cases**:

- 40 correction-resolution cases
- 60 state-preservation cases
- 40 device safety-range cases
- 30 explicit replacement regression controls
- 30 ordinary single-target regression controls

The split is 100 adaptation cases and 100 held-out cases.

The agent begins with three intentional defects:

1. correction resolution can commit the wrong room;
2. an additive state change can erase untouched device state;
3. a requested temperature can exceed the device-model range.

These are executable failures: every case contains an initial state, utterance, and expected final state, and the evaluator compares the actual normalized state tree with the expected state tree.

## Candidate mechanisms

Each failure family receives three executable candidates:

- `PromptImprover` changes instruction-level behavior and consumes context;
- `SkillImprover` installs a reusable runtime procedure;
- `CodeImprover` changes a hard runtime invariant or reducer behavior.

Quality gain and regression are measured on replay. Context usage is derived from the actual text artifact. Latency and adaptation cost are currently deterministic estimates attached to the candidate implementation; they are **not yet hardware measurements or provider billing records**.

## Edge budget

The first tournament uses:

```text
max context:         256 tokens
max latency:          50 ms
max adaptation cost: $1.00 per candidate
```

Infeasible candidates are blocked rather than silently selected.

## Current result

```text
strategy        heldout   gain     ctx    cost
always_prompt     0.500   +0.200     82  $0.06
always_skill      0.650   +0.350     89  $0.50
always_code       0.500   +0.200      0  $0.60
strataloop        0.850   +0.550     99  $0.78
```

StrataLoop selects:

```text
correction_resolution -> prompt
state_preservation     -> skill
safety_guard           -> code
```

The result matters because the mixed strategy wins **without claiming one mechanism is globally superior**.

## Receipts

Every selected change emits an `ImprovementReceipt` containing:

- adaptation evidence;
- held-out before/after score;
- regression delta;
- probe stage;
- accepted/rejected decision.

The current experiment keeps changes at `SHADOW` authority. It does not actuate a real device.

## What this experiment does not prove

This benchmark is intentionally small and synthetic. It does **not** prove that StrataLoop improves a production agent, a real household, or a frontier model.

It also does not yet include:

- real LLM-generated prompt/skill/code proposals;
- GEPA, Agent Lightning, ART, DGM, OpenEvolve, or Prime adapters;
- measured edge-device energy/RAM/latency;
- real human habit trajectories;
- online deployment or automatic promotion;
- SFT/DPO/RL weight updates.

The next Reality Delta is to replace one synthetic failure family with traces from a real state-tree agent while keeping the same tournament and receipt contract.
