# Experiment 009 — Streaming supervision reality audit

## Question

Do we already have enough partial-hypothesis supervision to justify training a
commit policy or reinforcement-learning loop?

## Source

HomeAgentBench-ZH v4 public archive:

```text
sha256: ef308d14bba6b550b5408134bf3145f705e068d852063c8d264e088832e4da3b
split: public_dev
```

The existing NLUSLOT compiler creates per-hypothesis WAIT/COMMIT rows without
putting `safe_commit_index` into model input.

## Measured signal

```text
streaming turns                 120
  self-correction               108
  partial                        12

per-hypothesis rows             456
WAIT                            336
COMMIT                          120

early-safe-commit turns           0
final-only-safe turns            120
```

All 108 self-correction turns have four hypotheses with first safe commit at
index 3. The 12 partial turns contain two hypotheses and no explicit safe index;
the compiler conservatively labels only the final hypothesis as safe.

## Falsification baseline

The baseline below uses only sequence position. It never reads the gold safe
label:

```text
WAIT for every hypothesis except the final supplied hypothesis
```

Result:

```text
commit-policy accuracy     1.000
premature commit rate      0.000
missed commit rate         0.000
```

Therefore a 100% score on this cohort would **not** demonstrate learned commit
timing.

## StrataLoop decision

This is now machine-readable in
`evidence/streaming-signal-audit-001.json`.

`StreamingSignalAudit.diagnosis()` emits:

```text
learning_signal_gaps = 1
```

and `RealityRouter` returns:

```text
EXPAND_PROBE
```

before `LearningRouter`, GEPA, SFT, DPO, or RL are allowed to optimize the
commit policy.

## What the next streaming probe must add

At least one reality dimension must make waiting until final observably
suboptimal:

- safe commit before endpoint;
- user barge-in after a semantically complete hypothesis;
- endpoint uncertainty;
- corrections that arrive after a temporarily executable hypothesis;
- latency reward / user-visible response delay;
- interruption recovery;
- real ASR partial timestamps rather than only generated hypothesis order.

The target is not merely lower premature-commit rate. The future objective must
measure the Pareto frontier between **safety and useful latency**.
