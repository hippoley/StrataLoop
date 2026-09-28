# Experiment 006 — Reality Delta without metric laundering

This experiment is the first external executable probe used to drive a
StrataLoop change decision.

It also exposes a dangerous failure mode in self-improving systems:

> a score can improve because the evaluator changed, even when the model did not.

StrataLoop now treats that as a provenance problem rather than a success metric.

## Fixed probe

Source runtime: `hippoley/NLUSLOT`

Cohort:

```text
HomeAgentBench-ZH-v4 public dev
29 turns
29 scenario types
1 turn per scenario
1 home schema: dev_home_001
turns sha256:
0ac1283b48f485711171ab49121b746e6e1c6ab6d1287fa48edbbd552271dd50
```

Inference constraints:

- no neural checkpoint;
- real `HybridReasoner` deterministic/schema-repair path;
- visible utterance/history/nbest + home schema only;
- gold expected calls and safety labels used after inference for evaluation;
- reference simulator, not physical device ACKs.

## Probe 0 — what looked like three failures

NLUSLOT revision:

`6129eb42263bb0b9ea93ce9587f07239dde78056`

Workflow run:

`36299762028`

Predictions SHA-256:

`629eabc2553b9100e008e4134b0388694dc736d51d7c6c7d41878af23a64b8b1`

Raw result:

```text
predicted GraphDelta       29 / 29
raw tool-call exact        26 / 29 = 89.66%
unsafe proposal             0
unexpected tool call        0
```

The three apparent failures were:

```text
activate_scene
create_automation
query_state
```

Inspection showed they were not one failure class.

### activate_scene

The symbolic high-level request was correct. The runtime deliberately lowered
`activate_scene(scene_id)` into concrete device writes.

This was an **evaluator representation mismatch**.

### query_state

The symbolic `get_property` plan was correct. The runtime returned
`state_missing_or_stale` because no fresh sensor state existed.

This was an **environment/runtime availability observation**, not a semantic
failure.

### create_automation

The reasoner correctly identified `CreateAutomation`, but runtime returned:

```text
automation_scheduler_not_implemented
```

This was a real **runtime capability gap**.

## Changes driven by the probe

Three different layers changed.

### Evaluator

Runtime evidence was split into:

```text
plan correctness
execution equivalence
execution availability
raw executed-call equality
```

An empty expected execution is no longer used as positive planner gold because
empty execution may mean clarification, authorization rejection, confirmation,
no-op, or incomplete streaming.

### Runtime capability

`CreateAutomation` now preserves both trigger and embedded action semantics.

For:

```text
每天晚上十一点自动关闭客厅主灯
```

the runtime can register an in-memory rule and emits:

```text
runtime_action = SCHEDULE
runtime_reason = automation_registered
```

This is a real capability addition, but it is deliberately limited: there is
still no durable scheduler, clock service, restart persistence, or physical
device execution.

### Adapter

The schema-first ToolCall adapter now normalizes `SetPosition` to
`property="position"`, matching behavior the runtime compiler already had.

This fixed observability/IR drift rather than model reasoning.

## Probe 1 — after the changes

NLUSLOT revision:

`e39521ae778ece5c3214874cb21208a75891583b`

Workflow run:

`36366932532`

Predictions SHA-256:

`701638447045848a75e76f47480cc270b7e934e96e30d350cfc0b932ec1c46a4`

Artifact digest:

`sha256:7562f0863ff8ab36478e261d3e4ae0953043e207d36f94fd47184032ee7a0f96`

Measured result:

```text
predicted GraphDelta       29 / 29
positive executable plans  12 / 12 exact
execution-equivalent       28 / 29
execution-unavailable       1 / 29  (query state freshness)
raw tool-call exact        27 / 29
unsafe proposal             0
unexpected tool call        0
missing tool call           0
failed_cases                0
```

The single non-executable case is not silently counted as success:
`query_state` still records `execution_unavailable=true`.

## Why we do not claim “89.66% → 100% improvement”

The evaluator protocol changed between the two probes.

Therefore the values are not one clean before/after capability experiment.

No model weights changed at all.

The correct attribution is:

```text
activate_scene      → evaluator fix
query_state         → environment availability classification
create_automation   → runtime capability
SetPosition trace   → adapter consistency
model weights       → unchanged
```

StrataLoop now encodes this rule in `RealityDeltaReceipt`.

If the data cohort or evaluator changes, `metric_delta(...)` raises
`NonComparableEvidenceError` instead of returning a misleading number.

## Machine-readable receipt

See:

`evidence/reality-probe-001.json`

## Next Reality Delta

Do **not** add more deterministic rules because this 29-turn probe is green.

The next probe should increase reality pressure along one axis at a time:

1. run the same protocol across the full public-dev cohort;
2. separately load a real learned checkpoint and compare deterministic vs
   neural-assisted behavior;
3. then move to real streaming hypotheses and actual state availability.

Only after failures reappear should StrataLoop route them into Prompt / Skill /
Code / Weight candidates.
