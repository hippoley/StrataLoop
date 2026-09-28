# Experiment 008 — Learned checkpoints become first-class Arena candidates

## Goal

A neural checkpoint should not enter StrataLoop merely because a `model.pt`
exists.

The checkpoint must be bound to:

- model SHA-256;
- source-code revision;
- architecture;
- training report;
- training/evaluation data hashes;
- prediction artifact hashes;
- validation probe ID and cohort hash;
- evaluator revision.

NLUSLOT now emits this as `candidate_manifest.json`.

## Selection boundary

StrataLoop loads the manifest through
`strataloop.adapters.learned_candidate`.

A learned policy is rejected before Arena entry when:

- manifest version is unknown;
- source revision is missing;
- model SHA is missing;
- probe ID differs;
- validation cohort differs;
- evaluator revision differs;
- measured prediction SHA is not bound into the manifest.

Only then is it converted to:

```text
ArenaContender
provider = nluslot.<architecture>
kind     = WEIGHTS
split    = validation
```

The proposal carries runtime and adaptation resources separately:

```text
runtime:
  latency
  RAM
  energy
  network dependency

adaptation:
  training/search cost
  wall time
  GPU hours
```

## Final evidence

A learned checkpoint cannot claim model improvement from output differences
alone.

`model_weight_reality_receipt(...)` explicitly records:

```text
ChangeKind.MODEL_WEIGHTS
model SHA
candidate ID
source revision
```

Numeric before/after model claims are still legal only when the cohort and
evaluator are unchanged.

## Current reality boundary

The existing A100 Copy checkpoint is documented in NLUSLOT, but its actual
checkpoint/prediction artifact is not currently available through the connected
GitHub or file library. Therefore this experiment implements the provenance and
Arena path but **does not claim that the A100 model has entered Probe 002 yet**.

The next closure condition is concrete:

1. recover or rerun a real learned checkpoint;
2. produce `candidate_manifest.json`;
3. run the exact 290-turn Probe 002 cohort;
4. bind prediction SHA and evaluator revision;
5. enter the WEIGHTS contender into FamilyArena;
6. evaluate the frozen winner on an untouched held-out cohort.
