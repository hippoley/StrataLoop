# Experiment 010 — The first real weights candidate loses to no change

## Result

StrataLoop now has an end-to-end, provenance-bound `MODEL_WEIGHTS` reality
delta.

The result is intentionally **not** a model win.

A real `SchemaCopyParser` student was trained with backpropagation from
deterministic HybridReasoner teacher outputs. The checkpoint then entered the
same NLUSLOT runtime on a home-disjoint transfer cohort.

The measured result was:

```text
adaptation
  train: 29 turns, dev_home_001
  dev:   20 turns, dev_home_008

transfer probe
  96 turns
  27 scenarios
  10 homes
  home overlap with adaptation = 0
  turn overlap with adaptation = 0
```

The neural parser produced a grammar-valid proposal on all 96 turns:

```text
neural proposal PARSED  96 / 96
neural selected          0 / 96
repair selected          96 / 96
```

More importantly, artifact-level differences did **not** become behavior-level
differences:

```text
prediction artifact SHA changed       yes

final RequestIR changed                 0 / 96
final GraphDelta changed                0 / 96
runtime metrics changed                 0 / 96
final reasoning request changed         0 / 96
```

Both baseline and candidate therefore remained:

```text
execution-equivalent rate  0.875
plan exact rate             1.000
tool-call exact rate        0.8229167
actionable agent defects    8
```

## Why this matters

A naive self-improvement system could easily tell the following story:

```text
model trained
→ checkpoint changed
→ prediction artifact hash changed
→ model influenced the trace
→ "learning happened"
```

That conclusion is false here.

The final system behavior was identical.

StrataLoop now distinguishes:

```text
weights changed
    ≠
trace changed
    ≠
behavior changed
    ≠
quality improved
    ≠
candidate should be promoted
```

## Edge cost

The weight candidate also had a measurable runtime cost on the GitHub-hosted
Azure x86_64 CPU runner:

```text
checkpoint size            64,819 bytes
checkpoint load             1,168.48 ms
neural batch amortized         45.93 ms / case
hybrid post-neural p95          1.57 ms
combined conservative p95      47.50 ms
peak process RSS              275.88 MB
energy                         unknown
TTFT                           unsupported
```

This is not deployment-device evidence. It is sufficient to prove that the
candidate is not free.

## Mechanical decision

The real evidence is stored in:

```text
evidence/learned-smoke-003.json
```

The regression test rebuilds the measured candidate as a `WEIGHTS`
`ArenaContender`.

Because:

```text
measured quality gain = 0
```

`FamilyArena.decide()` returns:

```text
KEEP_INCUMBENT
```

before held-out promotion is even considered.

The no-change incumbent is therefore a real competitor, not an implicit
fallback.

## Provenance

Authoritative NLUSLOT workflow:

```text
run:      36376359107
revision: 7e69d0248071dded045f0184f84b997388458563
artifact: 10950719393
artifact digest:
sha256:96ff10354ba4a366824a30733f0f6ce59e9595988f805111dbf3eb246c1becc5
```

Candidate checkpoint:

```text
candidate: teacher-smoke-7e69d024
model SHA:
b0cb04fc9f3c65989d516ab0576805da27ea1d1b1c6750b4b454fff04e92a113
```

Probe cohort:

```text
4865d3d0f248f3c4b1f1e77a7598dea11769996cd4e47fe006211d8cd41e31c5
```

## What this does not prove

This student used only six optimizer steps over a tiny teacher-distillation
adaptation set. It is an engineering closure of the weights path, not a serious
attempt to beat the incumbent.

The next weights experiment should therefore change the *candidate quality*,
not weaken the neural selection gate:

1. recover the historical A100 Copy checkpoint, or rerun a real training budget;
2. run a Needle-inspired or pretrained/distilled candidate;
3. keep the exact same home-disjoint evidence protocol;
4. require a real behavior change and positive measured gain;
5. still let no-change win when the candidate cannot justify its edge cost.
