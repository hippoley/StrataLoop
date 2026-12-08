# Mini-Frontier-Lab adaptation: chain-of-environments for StrataLoop

Status: typed composition contract plus controlled SAT integration; CI observations are synthetic and do not establish external generalization.

Reference:
- Paper: https://mini-frontier-lab.ai/paper/mini-frontier-lab.pdf
- Code: https://github.com/facebookresearch/Mini-Frontier-Lab
- Evaluated task surface: 29 long-horizon LLM R&D tasks; the full-loop composes five
  training stages, while the meta-task builds one framework and fans it out to four
  independent task domains.

## Why this matters

Mini-Frontier-Lab changes the unit of evaluation. Instead of asking whether an agent
can solve one isolated task, it asks whether one environment's deliverable can become
the next environment's initial state, and whether a reusable framework built once
transfers to several downstream domains.

StrataLoop already has bounded meta-selection, meta-promotion, evaluation reuse,
graph composition, portable evidence, and explicit promotion gates. It does not yet
have one generic, typed contract for composing those experiments as a chain or as a
fan-out tree. This change adds that missing composition boundary without replacing
those existing mechanisms.

## What we adopt

| MFL mechanism | StrataLoop adaptation | Guardrail |
| --- | --- | --- |
| Initial state + goal + constraints + grader | EnvironmentSpec pins input/output schemas, cohort, evaluator, grader digest, environment revision, metric baseline/frontier and budget | no unpinned evaluator or cohort |
| Chain-of-environments | EnvironmentArtifact is an immutable JSON hand-off with an envelope SHA-256 (metadata + payload) and parent digest; run_chain passes the exact artifact to the next stage | fail closed on schema, digest, deliverable or budget failure |
| Full-loop final evaluation | Each stage emits a frontier-normalized score; a chain only completes when every stage produces a valid artifact | a stage score is not a final-system score |
| Meta-task tree | run_fanout sends one framework artifact to distinct domains with distinct cohort digests | same framework bytes; independent leaf cohorts |
| Agent behavior analysis | summarize_result_transitions measures tune vs pivot after results | descriptive metric only; no automatic pivot policy |

Frontier score follows the MFL normalization:

- Higher is better: (value - baseline) / (frontier - baseline).
- Lower is better: (baseline - value) / (baseline - frontier).
- The result is clipped to [0, 1]; invalid deliverables score zero and cannot hand off.

The baseline, frontier, evaluator revision, grader digest and cohort digest must be
pinned per environment snapshot. If a frontier changes, publish a new benchmark
revision; do not silently re-score old trials against a moving target.

## StrataLoop's first domain-specific composition

The initial chain should reuse existing SAT and evidence components rather than
invent another solver:

1. Source / canonical input — pinned DIMACS or graph input with source digest.
2. Knowledge construction — bounded structural facts or candidate mappings.
3. Transfer / execution — apply only a compatible mapping or transferred witness.
4. Independent correctness check — verify the resulting SAT witness or graph
   certificate, with the verifier revision pinned separately.
5. Final held-out audit — evaluate the complete chain on a disjoint, externally
   sourced cohort and charge every discovery, transfer, replay and verification cost.

The canonical SAT implementation is src/strataloop/multiround_chain_experiment.py and is covered by tests/test_multiround_chain_experiment.py. It composes the existing kernel, portable state export/restore and a separate certificate checker. The synthetic cohorts remain plumbing and transfer controls; the final externally sourced holdout is still open. See docs/RSI-MULTIROUND-CHAIN-EXPERIMENT.md for the measured cost boundary.

## Meta-task adaptation

Build one reusable evidence/selection framework without knowing the leaf task, then
copy the exact framework artifact into independent leaf environments. Initial
candidate domains are:

- SAT witness / solver-selection tasks;
- graph-coloring or graph-certificate tasks;
- agent trajectory / tool-action replay tasks.

The domains must use separate task cohorts and their own pinned graders. A framework
that helps SAT but harms graph or agent traces is not a cross-domain win. Report each
leaf separately and aggregate only after exposing failures and missing leaves.

## Research pivot measurement

Record the next move after every inspected result. At minimum distinguish:

- tune: another run within the same hypothesis;
- pivot: a materially different algorithm, representation, data source or
  architecture;
- debug, evaluate, deliver, and stop.

Report pivot rate, tune rate and tune-to-pivot ratio. This does not imply that more
pivots are always better. The future question is whether a pivot was justified by
negative evidence and whether it improved held-out results per unit cost.

## What this implementation does not claim

- It does not reproduce MFL's 8-GPU environments, LLM training tasks or hidden grader.
- It does not establish that StrataLoop can train a foundation model or run full RSI.
- It does not turn CI success into a research-performance result.
- It does not prove cross-family generalization or independent external adoption.
- It does not implement a policy that automatically pivots or changes its own research
  strategy.

## Acceptance criteria for the next experiment

1. At least three chained stages with exact artifact digest hand-off.
2. A final evaluator on a cohort never used for selection or stage-local tuning.
3. A framework fan-out to at least three independent task domains.
4. Fixed baseline/frontier and evaluator/grader identities for the complete trial.
5. Full cost accounting, including search, failed attempts, transfer and audit.
6. Paired direct / chained / fan-out baselines over multiple seeds.
7. No promotion if any required leaf is missing, invalid or materially regresses.
8. Independent reproduction before making an RSI or generalization claim.

The contract tests establish hand-off semantics, basic fan-out isolation, negative-transfer rejection and content-addressed payload reduction. The remaining criteria—remote artifact resolution, real multi-stage agents, external holdouts and independent reproduction—are open research work. See the v0.6 chain evidence receipt at evidence/multiround-chain-v06-ci-20261208.json.
