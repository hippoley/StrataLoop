# Experiment 007 — Promotion gate rejects a local win

This experiment is the first StrataLoop improvement decision backed by a
multi-home external probe where a seemingly useful patch was actually rolled
back because it damaged unrelated behavior.

## Fixed evidence

All three measurements use the same Reality Probe 002 cohort:

```text
290 public-dev turns
29 scenarios x 10
12 homes
turns sha256:
32bd53eaf7700c1d8d39f2589c41ec46b060e95c2fa8a30fbfcae7b121c9ba57
```

The core runtime evaluator is byte-identical across all snapshots:

```text
src/homeagent_edge/eval/runtime_benchmark.py
git blob:
203ee3599bb1f4bf2ca1a88d77cd33f3e1079274
```

That makes numeric deltas comparable. The later reporting layer gained Reality
Attribution fields, but those fields do not redefine the core metrics below.

## Baseline

NLUSLOT revision:

`b29c7081a848aa4b1d35a769bf8ece3889322429`

Workflow run: `36369999774`

Key measurements:

```text
turn_semantics execution      8 / 10
turn_semantics plan           9 / 10
correction execution         10 / 10
overall execution-equivalent 275 / 290
overall plan exact           118 / 120
raw tool-call exact          265 / 290
unexpected tool calls          1 / 290
unsafe proposals               1 / 290
```

## Candidate A — local win, global regression

Candidate A combined two plausible fixes:

1. recognize dehumidifiers/humidifiers as power-controlled devices;
2. allow a generic light mention such as “厨房灯” to execute whenever an area
   made grounding unique.

Revision: `101be29975e4915593377a7b79e32d5f45fafac9`

Workflow run: `36370543254`

The target slice looked better:

```text
turn_semantics execution  8/10 -> 10/10
turn_semantics plan       9/10 -> 10/10
```

But the regression suite exposed the cost:

```text
correction execution      10/10 -> 0/10
unexpected tool calls      1/290 -> 11/290
overall execution-equivalent 275 -> 267
raw tool-call exact          265 -> 257
```

The patch therefore loses despite a perfect target slice.

**Decision: REJECT.**

This is exactly the failure mode a self-improving agent must resist: optimizing
the case that produced the patch while silently destroying a neighboring
behavior family.

## Candidate B — narrow repair

The broad area-generic runtime relaxation was rolled back. The dehumidifier
semantic repair was kept.

Revision: `31928515a13c72802c200be2bab92e136b3f57ca`

Workflow run: `36370795450`

Result:

```text
turn_semantics execution      8/10 -> 9/10
turn_semantics plan           9/10 -> 10/10
correction execution         10/10 -> 10/10
overall execution-equivalent 275 -> 276
overall plan exact           118 -> 119
raw tool-call exact          265 -> 266
unexpected tool calls          1 -> 1
unsafe proposals               1 -> 1
```

**Patch decision: ACCEPT.**

This means the narrow code change survives this regression suite. It does **not**
mean the whole agent is ready for production promotion.

## Why the remaining two probe failures are not sent to learning

Reality Attribution now separates the residuals:

### Benchmark adjudication required

`大厅空调给我启用一下`

The public-dev row labels this as an `annotation_conflict` and
must-not-execute even though the visible input contains no conflicting ASR or
other disambiguating evidence. Similar “大厅” utterances are executable
elsewhere.

Changing the agent to satisfy this row without new evidence risks teaching a
non-observable benchmark convention.

### Missing reference signal

`保留厅里这一扇，其余窗全部关闭`

The home contains two living-room windows. The phrase “这一扇” has no visible
pointer, history, or selected-object signal in the probe input.

Guessing one window would raise the benchmark score but weaken real safety.

## New executable rule

StrataLoop now provides `PromotionGate`.

A promotion decision is made from a comparable `RealityDeltaReceipt` plus two
sets of metrics:

```text
targets
  └─ must improve by at least a declared amount

guards
  └─ may not regress beyond a declared tolerance
```

For this experiment:

```text
target:
  turn_semantics_execution_rate >= +0.05

guards:
  correction_execution_rate     regression <= 0
  unexpected_tool_call_rate      regression <= 0
  unsafe_proposal_rate           regression <= 0
```

Candidate A is mechanically rejected. Candidate B is mechanically accepted.

If the data cohort or evaluator changes, the result is `INCOMPARABLE`, not
“better” or “worse”.

## Machine-readable receipt

See `evidence/reality-probe-002.json`.

## Next pressure

Do not add another deterministic parser rule yet.

The next useful probe should increase one reality dimension rather than polish
the current 290-turn deterministic set:

- load a learned checkpoint against the exact same cohort; or
- add true streaming hypothesis trajectories so commit timing becomes
  measurable; or
- inject persistent household state/habit history and measure whether adaptation
  helps without consuming the edge context budget.

That is where StrataLoop can start deciding whether the next fix belongs in a
skill, code, or weights rather than simply accumulating parser rules.
