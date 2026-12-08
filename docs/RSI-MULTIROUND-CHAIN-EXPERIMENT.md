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

Three arms isolate the source of any gain:

- **Direct** creates a fresh kernel for the source task and every target task.
- **Persistent** uses one in-process kernel across source and target tasks, with
  the same independent certificate audit but no state serialization.
- **Portable chain** solves the source once, serializes its bounded memory,
  restores it in a new kernel object, then attempts each target using
  revalidated memory candidates before allowing the existing solver fallback.

The kernel now checks the most recent compatible memory candidates before
generic constant candidates. This changes only probe order: every remembered
witness is still checked against the complete target CNF, and failed candidates
fall through to the normal search path.

The report includes:
- solver invocation counts;
- memory-hit counts;
- task and certificate completion;
- the same independent certificate audit in all arms;
- direct, persistent and portable-chain wall-clock time;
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
no source or prior target witness should transfer. Only versions with matching
audit scope should be used for comparative conclusions.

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

The v0.5 CI run adds a third regime in which source and target tasks have
distinct non-constant satisfying assignments. The expected result is zero
memory hits across targets, with solver fallback on every target and successful
independent certificate audits. This is a negative control for unsafe or
over-eager reuse, not evidence of generalization. Results are pending the
corresponding CI artifact and digest audit.

## Reproduction

```bash
python -m unittest discover -s tests -p test_multiround_kernel.py -v
python -m unittest discover -s tests -p test_multiround_chain_experiment.py -v
python -m strataloop.multiround_chain_experiment --repeats 3 --targets 4
```

The GitHub Actions job `meta-harness` runs the tests and archives
`multiround-chain-experiment.json` as the `multiround-chain-experiment-report`
artifact.
