# MultiRoundKernel × Environment Chain integration probe

This probe wires existing StrataLoop capabilities together; it does not add a new
solver or claim recursive self-improvement.

## Three stages

1. Discovery: run task A with the existing bounded MultiRoundKernel, then export
   its bounded witness memory.
2. State transfer: import that state into the next stage and run a different task B.
   The kernel checks every imported witness against the complete target CNF.
3. Independent audit: parse task B again from its original bytes and verify the
   transferred result using external_dimacs.verify.

The hand-off uses the generic EnvironmentArtifact envelope, including parent
lineage and schema checks. Source tasks are represented as ASCII DIMACS strings
inside JSON so the artifact remains portable and hashable.

## What this probe can establish

- Existing kernel state can cross a typed environment boundary.
- Task B's witness is checked against task B, not trusted because it appeared in memory.
- The final stage independently re-parses and verifies the target witness.
- The experiment fails closed if either task has no verified SAT witness.

## What it cannot establish

- Cross-family generalization: both tasks are SAT instances.
- A new learning algorithm: the existing bounded witness memory is reused.
- Net speedup: one paired example is a wiring test, not a benchmark.
- External generalization or RSI.

## Next experiment

Run paired cohorts with three arms: direct task B, task B with task A's exported
state, and a shuffled/unrelated task A control. Keep task B and evaluator bytes
identical within each pair. Charge task A discovery, serialization, transfer,
task B execution and independent verification. Require equal completion and
independently verified witnesses before comparing cost. Use multiple seeds and
disjoint audit cohorts; report per-task and end-to-end costs separately.
