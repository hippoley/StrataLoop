# Cross-domain evidence-contract fan-out

Status: executable cross-domain consumption probe. It is not a learned
meta-optimizer, broad generalization result, or recursive self-improvement claim.

## Question

Can one immutable, versioned evidence contract be consumed unchanged by
independent verifiers in SAT, Graph coloring, and Agent action-evidence domains,
while each branch pins its own cohort and grader?

This tests the *composition boundary* suggested by Mini-Frontier-Lab's
meta-task tree. It does not reproduce the paper's learned framework or its
training environments.

## Shared artifact

The exact same `EnvironmentArtifact` envelope is passed to all
three branches. It requires:
- SHA-256 identities;
- a pinned cohort;
- a pinned evaluator and grader;
- fail-closed acceptance;
- no execution authority.

The fan-out receipt checks that every branch consumed the same artifact
envelope digest, while the three branches carry distinct cohort digests and
distinct grader revisions.

## Domain adapters

| Domain | Existing component | What is verified | What is not claimed |
| --- | --- | --- | --- |
| SAT | `MultiRoundKernel` + independent CNF checker | A solver-produced witness satisfies the pinned CNF | No physical execution or hard-SAT frontier |
| Graph | `graph_replay.replay` | Pinned graph-coloring certificates and task/result coverage | No graph hardware execution |
| Agent action evidence | `bound_evidence.verify` over `evidence/reality-probe-002.json` | A narrow candidate satisfies the consumer-pinned promotion policy on the same cohort/evaluator | Reported-metrics consistency only; no runtime replay |

The Agent branch uses the committed Reality Probe 002 baseline and narrow
candidate. Its policy requires a positive improvement in turn-semantic
execution rate while guarding correction execution, unexpected tool calls,
and unsafe proposals. The receipt explicitly preserves the verifier's
`baseline_bytes_bound_reported_metrics_only` scope and never grants production promotion.

## Acceptance criteria

1. One framework artifact envelope is byte-identical at all branch inputs.
2. Cohort digests are distinct across SAT, Graph and Agent evidence.
3. Grader revisions are distinct and pinned per domain.
4. Each branch returns a complete receipt and an explicit scope.
5. No branch claims execution authority or RSI verification.
6. The Agent metrics-only scope remains visible in the final report.

## Limits and next experiment

This probe demonstrates that a shared evidence contract can be consumed by
three existing domain adapters. It does not demonstrate that the same learned
algorithm improves all three domains. The adapters remain domain-specific,
and the task cohorts are small or previously reported.

The next meaningful step is to replace the small SAT/Graph fixtures with
predeclared external holdout cohorts and to add a true Agent action-trace replay
that checks action ordering, preconditions, side effects and postconditions.
Only then should we compare direct, chained and meta-task performance across
domains. Any aggregate score must preserve per-domain regressions and
incomparable evidence as explicit failures, never average them away.

## Reproduction

\`\`\`bash
python -m unittest discover -s tests -p test_meta_task_fanout.py -v
python -m strataloop.meta_task_fanout
\`\`\`

The CI job `meta-harness` archives the JSON result as
`meta-task-evidence-fanout-report`.
