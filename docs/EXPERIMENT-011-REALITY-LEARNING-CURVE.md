# Experiment 011 — Lower loss is not a Reality Delta

Probe 004 scaled the same learned-policy family that entered the weights path in
Probe 003.

The family was held constant:

```text
schema_copy_v1
+ deterministic HybridReasoner teacher distillation
+ byte-level autoregressive RequestIR
```

Only adaptation resources increased.

## Learning curve

```text
                         Probe 003        Probe 004
train turns                  29               144
optimizer steps               6                30
parameters               14,664            34,540
training wall time          25.8s            284.9s
dev loss                    4.321            3.868

incumbent score             0.875            0.914
raw shadow score            0.542            0.527
relative shadow gain       -0.333           -0.387
```

The optimizer became better at its token objective.

The learned policy became **worse relative to the incumbent**.

That distinction is now executable in StrataLoop.

## Budget decision

`LearningFamilyBudgetGate` compares repeated investments into the same learning
family. It normalizes each shadow candidate against the incumbent measured on
the same cohort, so learning-curve points can use different held-out homes
without pretending their raw scores are directly interchangeable.

For the real Probe 003 → Probe 004 curve:

```text
train data       ~4.97x
steps             5.00x
parameters        2.36x
wall time        11.06x
dev loss delta   -0.453
relative reality gain delta
                 -0.0538
```

The mechanical decision is:

```text
KILL_CURRENT_SCALING_STRATEGY
```

The kill scope is deliberately narrow:

```text
schema_copy_v1
+ deterministic teacher distillation
+ byte-level RequestIR
+ "more of the same" scaling
```

It does **not** kill:

- model-weight adaptation in general;
- Needle-inspired candidates;
- pretrained/distilled candidates;
- a materially different objective for SchemaCopy.

## Why this matters

A conventional training loop can keep spending compute because validation loss
is improving.

A continual-intelligence control plane needs a different stopping rule:

```text
optimization improved
    but
reality metric did not
    and
resource spend increased
    =>
stop funding this learning hypothesis
```

This is the first StrataLoop experiment where the system does not merely reject
one checkpoint. It rejects the **current scaling strategy** and reallocates the
next probe to a different learning family.

## Next probe

Probe 005 uses the exact Probe 004 home partition and held-out cohort to test
`needle_inspired_v1` as an independent family.

Cross-family claims require identical `cohort_sha256`.

That is enforced by `CrossFamilyShadowArena`.
