# MultiRoundKernel: three-stage environment-chain experiment

Status: executable integration experiment; CI report is the source of measured
results. This is not an RSI claim.

## Research question

Can a witness discovered by the existing bounded `MultiRoundKernel` be exported
as a portable state artifact, restored in a fresh kernel instance, and reused
on later related SAT tasks only after the target CNF independently validates it?

This isolates the composition question introduced by Mini-Frontier-Lab:
does one environment's deliverable become a useful, verifiable initial state
for the next environment?

## Three stages

1. **Source discovery** — run the existing `MultiRoundKernel` against one
   SHA-256-pinned DIMACS task. The solver's witness is accepted only after the
   kernel's normal certificate verification. Export a versioned state snapshot.
2. **Target transfer** — instantiate a fresh kernel, restore the snapshot, and
   run related target tasks. Every imported witness is checked against the
   complete target CNF before it can count as a memory hit. If it is incompatible,
   the kernel falls through to the fixed solver portfolio; a valid solver result
   may add a new witness to bounded memory for later tasks. The stage fails
   closed only when neither a verified memory candidate nor a verified solver
   result can complete the task.
3. **Independent audit** — parse every pinned CNF again and check every
   certificate with a separate verifier implementation. Confirm that each
   target followed an accounted route: a verified memory hit or a successful
   solver fallback after memory rejection.

The chain receipt binds the three stages with parent-linked artifact-envelope
digests, pinned environment/evaluator/grader revisions, cohort digests, and
per-stage wall-time budgets.

## Direct control

Four arms isolate the source of any gain:

- **Direct** creates a fresh kernel for the source task and every target task.
- **Persistent** uses one in-process kernel across source and target tasks, with
  the same independent certificate audit but no state serialization.
- **Portable embedded** serializes the bounded memory and repeats the source
  and target CNF bytes in each subsequent hand-off.
- **Portable content-addressed** serializes the bounded memory plus only
  source/target ID and SHA-256 references. Later stages resolve the references
  against the pinned immutable task manifest rather than embedding the CNF bytes
  again. This is a local manifest-resolver experiment, not yet a remote object
  store or a real cross-process fetch.

The kernel now checks the most recent compatible memory candidates before
generic constant candidates. This changes only probe order: every remembered
witness is still checked against the complete target CNF, and failed candidates
fall through to the normal search path.

The report includes:
- solver invocation counts;
- memory-hit counts;
- task and certificate completion;
- the same independent certificate audit in all arms;
- direct, persistent, embedded-chain and content-addressed-chain wall-clock time;
- output payload bytes for every stage artifact;
- the portable hand-off overhead relative to persistent in-process memory;
- per-stage elapsed cost and artifact lineage;
- independent audit outcomes.

Solver-call reduction is a work-count observation, not proof of lower end-to-end
latency. The initial v0.1 comparison showed fewer solver calls but omitted the
same independent audit from the direct arm; it was not a fair latency comparison.
The v0.2 experiment added a persistent control and memory-first probe order, but
still retained that audit asymmetry. Version v0.3 corrected the comparison: all three arms ran the same independent
certificate audit and charged it to wall time. Version v0.4 adds a mixed
compatibility cohort to measure negative-transfer rejection and fallback
recovery. Version v0.5 adds a fully unrelated-family negative control, where
no source or prior target witness should transfer. Version v0.6 adds a
content-addressed reference hand-off arm and per-stage serialized-payload byte
accounting. Only versions with matching audit scope should be used for
comparative conclusions.

## Cohort design and limits

Three regimes are now evaluated:

- **All-compatible positive control** — every target retains the source's unique
  assignment while permuting clauses and adding redundant constraints.
- **Mixed-transfer stress test** — the first target introduces a second unique
  assignment. Its source-memory candidate must fail, the solver must recover,
  and a later target from that second family should reuse the newly learned
  witness. Evaluator-only compatibility labels are kept outside the environment
  artifact and are used only for post-hoc diagnosis.
- **Unrelated-transfer negative control** — every target receives a distinct,
  non-constant satisfying assignment, different from the source and every other
  target. No remembered witness should pass; each target must use solver
  fallback. This checks false-positive memory reuse and bounded-memory pressure.
  Expected-family labels remain outside the environment artifact.

The hidden assignments and expected compatibility labels are not included in
the environment task payloads or supplied to the solver. Labels are retained
only by the outer evaluator for post-hoc diagnostics. These are **synthetic controlled-transfer tasks**, not external task-family
samples. They establish whether portable state hand-off, negative-transfer
rejection, fallback learning and false-positive rejection work.
They do not establish:
- generalization to unrelated SAT instances;
- performance on a difficult external SATLIB or industrial corpus;
- robustness under broad concept drift or adversarially contradictory constraints;
- a fair external frontier comparison;
- recursive self-improvement.

The next experiment must use a predeclared train/transfer/holdout split of
pinned external tasks, including both compatible and incompatible task pairs.
A transferred witness must be rechecked on every target; negative transfer
must be counted, not hidden. Compare fresh, persistent-in-process, and
export/restore modes with equal total solver and wall-time budgets.

## Observed v0.4 result

Source: GitHub Actions run
[47968695634](https://github.com/hippoley/StrataLoop/actions/runs/47968695634),
20/20 jobs successful. Three seeds, three repeats per seed, four targets per
task stream; all three arms ran the same independent certificate audit.

Across the three seed medians:

| Regime | Persistent / Direct wall time | Portable chain / Direct | Portable chain / Persistent |
| --- | ---: | ---: | ---: |
| All-compatible | 0.793–0.798x | 1.046–1.076x | 1.326–1.355x |
| Mixed-transfer | 0.853–0.894x | 1.133–1.176x | 1.296–1.380x |

Work counts:
- All-compatible: 5 direct solver calls versus 1 persistent/portable call;
  all 4 target tasks reused memory.
- Mixed-transfer: 5 direct calls versus 2 persistent/portable calls; 3 of 4
  targets reused memory, the incompatible target fell back to the solver, and
  a later target reused the newly learned family.
- Across mixed-transfer trials: 2 source-family hits, 1 new-family fallback,
  1 learned-family reuse, 0 false memory hits, and 0 missed learned-family
  reuses.

Interpretation: persistent in-process memory improved wall time on this small
synthetic workload. Portable export/restore reduced solver calls but remained
about 4.6–7.6% slower than direct in the all-compatible regime and 13.3–17.6%
slower in the mixed regime. It was about 29.6–38.0% slower than persistent
in-process memory. This is a measured hand-off cost, not a reason to remove
artifact lineage or verification.

The task stream is intentionally small and synthetic (32 variables, four
targets, planted unique assignments). These ratios are not transferable to
external or industrial SAT workloads. The next performance question is the
break-even point as solver cost, target count and cross-process isolation grow.

## v0.5 unrelated-transfer negative control

Source: GitHub Actions run
[47972590787](https://github.com/hippoley/StrataLoop/actions/runs/47972590787),
20/20 jobs successful. The third regime assigns every target a distinct,
non-constant satisfying assignment. Across three seeds, three repeats and four
targets per stream, all nine portable-chain trials completed and passed the
independent certificate audit. Across the 36 target executions there were
zero memory hits, 36 solver fallbacks and zero false-positive memory hits.
This verifies safe rejection and fallback in the controlled fixture; it is not
generalization to unrelated external SAT instances.

## v0.6 content-addressed hand-off optimization

Source: GitHub Actions run
[47973650001](https://github.com/hippoley/StrataLoop/actions/runs/47973650001),
20/20 jobs successful. Three seeds, three repeats, four targets per stream,
three regimes and four arms were evaluated. Every embedded and content-addressed
chain completed; all direct, persistent and chain certificate audits passed.

### End-to-end wall-time ratios

Values are ranges across the three seed-level medians; 1.0 means parity with the
reference arm.

| Regime | Embedded / Direct | Content-addressed / Direct | Content-addressed / Embedded |
| --- | ---: | ---: | ---: |
| All-compatible | 1.010–1.024x | 0.976–0.989x | 0.941–0.960x |
| Mixed-transfer | 1.117–1.148x | 1.070–1.077x | 0.938–0.964x |
| Unrelated-transfer | 1.135–1.312x | 1.152–1.268x | 0.970–1.014x |

### Serialized output payload size

| Regime | Embedded | Content-addressed | Reduction |
| --- | ---: | ---: | ---: |
| All-compatible | 14.7–15.0 KB | 6.28 KB | 57.2–58.0% |
| Mixed-transfer | 15.1–15.4 KB | 6.72 KB | 55.5–56.4% |
| Unrelated-transfer | 16.4–16.6 KB | 7.65 KB | 53.3–53.8% |

### Correctness and work counts

- All-compatible: 5 direct solver calls versus 1 in both chain arms; four
  target memory hits.
- Mixed-transfer: 5 direct calls versus 2 in both chain arms; three memory
  hits, one incompatible-family fallback and subsequent learned-family reuse.
- Unrelated-transfer: 5 calls in every arm, zero memory hits, and four safe
  fallbacks per chain trial.
- All 27 trials per chain arm completed and passed independent certificate
  audit. The unrelated regime produced 36/36 expected fallbacks and zero
  false-positive memory hits.

Interpretation: replacing repeated raw-CNF payloads with digest-pinned manifest
references reduced serialized stage-output bytes by 53–58%. It also improved
wall time by about 3.6–6.2% versus embedded hand-offs on compatible and
mixed-transfer cohorts. On unrelated tasks, where solver fallback dominates,
the timing difference was within roughly -1.4% to +3.0%. The compact chain is
near parity with direct execution on the easy all-compatible fixture, but
remains slower on mixed and unrelated tasks. It is a payload-efficiency
improvement, not proof of net research or solver speedup.

The manifest resolver in this experiment is local to the harness. A real
remote artifact store, network fetch cost, access control, expiry, revocation
and independent cross-process reproduction remain untested.

The report is retained as artifact 16129311508. ZIP SHA-256:
c53dcf063801db10dbb3bb89bf892564dcaa46f2ac179501413472deaef3f91f.
Extracted report SHA-256:
4d47680c799c88b75cb58dd07d1a02089b3bab5bc5be93c0ec532cbdc5108b3f.
See evidence/multiround-chain-v06-ci-20261208.json for the compact receipt.

## Reproduction

```bash
python -m unittest discover -s tests -p test_multiround_kernel.py -v
python -m unittest discover -s tests -p test_multiround_chain_experiment.py -v
python -m strataloop.multiround_chain_experiment --repeats 3 --targets 4
```

The GitHub Actions job `meta-harness` runs the tests and archives
`multiround-chain-experiment.json` as the `multiround-chain-experiment-report`
artifact.
