# Experiment 007 — Should the system learn at all?

Most self-improvement systems begin too late in the decision tree.

They already assume:

```text
failure → optimize something
```

Reality Probe 001 showed why that is unsafe and wasteful.

The three initial "failures" were actually three different causes:

```text
activate_scene     → evaluator representation mismatch
query_state        → environment/state availability
create_automation  → runtime capability gap
```

None of those should have triggered prompt optimization or RL.

Later, a symbolic `SetPosition` mismatch turned out to be ToolCall adapter drift
while the runtime compiler was already correct.

## New two-router architecture

StrataLoop now uses two different routers.

### RealityRouter

Question:

> Should this observation trigger learning at all?

Possible actions:

```text
FIX_SAFETY
FIX_EVALUATOR
FIX_RUNTIME
FIX_ADAPTER
RESTORE_ENVIRONMENT
EXPAND_PROBE
LEARN
PROMOTE
```

Priority is deliberately conservative:

```text
safety
  ↓
evaluator validity
  ↓
runtime capability
  ↓
adapter consistency
  ↓
residual semantic failure
  ↓
environment evidence
  ↓
probe expansion
  ↓
promotion
```

### LearningRouter

Only after `RealityRouter → LEARN` does the original question apply:

> Where should the learning live?

```text
memory
prompt
skill
code
weights
```

## Probe 001 decision

Final measured evidence:

```text
29 scenarios
12 / 12 positive executable plans exact
28 / 29 execution-equivalent
1 execution-unavailable
0 unsafe
0 unexpected
0 missing
0 failed cases
```

The correct next decision is **not** "train harder".

Because one query lacks fresh state evidence:

```text
RealityRouter
→ RESTORE_ENVIRONMENT
→ follow-up: EXPAND_PROBE
```

If that environment gap is closed and the probe remains green, the next action
is to increase reality pressure across more homes/turns rather than add another
deterministic rule.

## Why this matters for RSI

This creates a layer that prompt optimizers, skill generators, code evolution,
and RL systems usually do not own:

```text
Is the gradient pointing at the agent at all?
```

A system that cannot answer that question can recursively optimize the wrong
thing:

- train the model because the evaluator is wrong;
- rewrite prompts because a driver is unavailable;
- run RL because a scheduler does not exist;
- add memory because an adapter dropped a field.

StrataLoop's independent position is therefore not "another self-improver".

It is a **control plane for improvement attribution and mechanism selection**.

## What remains unproven

The RealityRouter rules are currently transparent engineering policy, not a
learned meta-controller.

The probe is still:

- public benchmark data;
- one turn per scenario;
- one home in Probe 001;
- deterministic/schema-repair reasoning;
- simulated execution.

A future meta-controller may learn the routing policy, but only after enough
attributed Reality Delta receipts exist to train it without rewarding evaluator
or environment artifacts.
