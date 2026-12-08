# MultiRoundKernel: three-stage environment-chain experiment

Status: executable integration experiment; CI report is the source of measured
results. This is not an RSI claim.

## Research question

Can a witness discovered by the existing bounded \`MultiRoundKernel\` be exported
as a portable state artifact, restored in a fresh kernel instance, and reused
on later related SAT tasks only after the target CNF independently validates it?

This isolates the composition question introduced by Mini-Frontier-Lab:
does one environment's deliverable become a useful, verifiable initial state
for the next environment?

## Three stages

1. **Source discovery** — run the existing \`MultiRoundKernel\` against one
   SHA-256-pinned DIMACS task. The solver's witness is accepted only after the
   kernel's normal certificate verification. Export a versioned state snapshot.
2. **Target transfer** — instantiate a fresh kernel, restore the snapshot, and
   run related target tasks. Every imported witness is checked against the
   complete target CNF before it can count as a memory hit. The target stage
   fails closed if a task does not verify through the transferred memory.
3. **Independent audit** — parse every pinned CNF again and check every
   certificate with a separate verifier implementation. Confirm that each
   target used the transferred witness and did not invoke a solver fallback.

The chain receipt binds the three stages with parent-linked artifact-envelope
digests, pinned environment/evaluator/grader revisions, cohort digests, and
per-stage wall-time budgets.

## Direct control

Three arms isolate the source of any gain:

- **Direct** creates a fresh kernel for the source task and every target task.
- **Persistent** uses one in-process kernel across source and target tasks, with
  the same independent certificate audit but no state serialization.
- **Portable chain** solves the source once, serializes its bounded memory,
  restores it in a new kernel object, then attempts each target using only
  revalidated memory candidates.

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
still retained that audit asymmetry. Version v0.3 corrects the comparison: all
three arms now run the same independent certificate audit and charge it to
wall time. Only v0.3 timing results should be used for comparative conclusions.

## Cohort design and limits

The source task has a planted unique assignment encoded as unit clauses.
Targets retain those unit constraints, permute clause order, and add redundant
clauses satisfied by the same assignment. The hidden assignment is not included
in the task payload or supplied to the solver.

This is a **synthetic related-task positive control**. It establishes whether
the state hand-off path functions when reuse should work. It does not establish:
- generalization to unrelated SAT instances;
- performance on a difficult external SATLIB or industrial corpus;
- robustness under concept drift or contradictory constraints;
- a fair external frontier comparison;
- recursive self-improvement.

The next experiment must use a predeclared train/transfer/holdout split of
pinned external tasks, including both compatible and incompatible task pairs.
A transferred witness must be rechecked on every target; negative transfer
must be counted, not hidden. Compare fresh, persistent-in-process, and
export/restore modes with equal total solver and wall-time budgets.

## Reproduction

\`\`\`bash
python -m unittest discover -s tests -p test_multiround_kernel.py -v
python -m unittest discover -s tests -p test_multiround_chain_experiment.py -v
python -m strataloop.multiround_chain_experiment --repeats 3 --targets 4
\`\`\`

The GitHub Actions job \`meta-harness\` runs the tests and archives
\`multiround-chain-experiment.json\` as the \`multiround-chain-experiment-report\`
artifact.
