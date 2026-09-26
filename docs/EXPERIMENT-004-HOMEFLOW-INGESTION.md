# Experiment 004 — Ingest the existing HomeFlow trajectory schema

## Why

The first StrataLoop benchmark is useful because it is executable, but its 200 cases were authored inside StrataLoop.

The next step should not be another synthetic benchmark. The user already has a much larger HomeFlow semantic-target corpus with the state/task semantics StrataLoop is supposed to learn around.

StrataLoop therefore adds an ingestion boundary for that existing schema instead of inventing a new trajectory format.

## Source provenance

The source dataset is intentionally **not committed to this repository**.

Observed source:

```text
file:   homeflow_train_targets_v0_2.jsonl
bytes:  15,026,647
sha256: cf6ab55ea6cba106176741d24c476753cbe6f123f296c06edbf08c01f9e7956d
turns:  6,430
conversations: 5,267
multi-turn conversations: 809
```

Selected corpus counts:

```text
context_clone               1062
correction                    750
set_value                     377
goal_request                  369
turn_semantics                365
streaming_self_correction     362
negation_scope                361
context_area_resolution       358
speaker_authorization         348
hard_ood                      339
multi_intent_program          291
cancel_task                   160
ambiguous_reference             8
```

Additional structure:

```text
streaming turns:           442
need_clarification turns:  652
must_not_execute turns:   1374
risk=high turns:          1077

target_delta operations:
create_task      5267
replace_target    375
update_task       354
clone_task        354
cancel_task        80
```

These numbers are a reproducibility snapshot for the source hash above. They are not benchmark scores.

## Important evidence boundary

This file contains **targets**, not production model failures.

StrataLoop must not convert every row into a `FailureEpisode`.

The ingestion flow is therefore:

```text
HomeFlow JSONL target
        ↓
HomeFlowTurn
        ↓
run an actual Agent
        ↓
actual target_delta
        ↓
semantic fingerprint comparison
        ↓
DeltaEvaluation
   correct / mismatch
        ↓ only on mismatch
FailureEpisode
```

Recurrence is also not inferred from dataset prevalence. A scenario being common in a corpus does not mean the deployed agent often fails on it.

`FailureEpisode.recurrence` is derived only from observed trials/failures supplied through `FailureStats`.

## What is implemented

`strataloop.ingest.homeflow` now provides:

- streaming JSONL parsing;
- corpus profiling without loading the full file into memory;
- semantic fingerprints for target deltas;
- target-vs-actual delta evaluation;
- mismatch labels for operation, nodes, task references, control type, exclusions, and safety gates;
- mapping of observed mismatches to StrataLoop failure families;
- risk escalation for `must_not_execute` violations;
- recurrence from observed failure statistics rather than corpus frequency.

A local provenance CLI is available:

```bash
python -m strataloop.ingest.homeflow_cli /path/to/homeflow_train_targets_v0_2.jsonl
```

It prints the SHA-256 and corpus profile without uploading the source.

## Failure-family bridge

Current mappings include:

```text
correction                  → correction_resolution / semantic_state_transition
streaming_self_correction   → premature_commit / commit_gate
context_clone               → state_preservation / task_stack
negation_scope              → constraint_scope / semantic_state_transition
cancel_task                 → cancellation / task_stack
ambiguous_reference         → reference_resolution / entity_resolver
context_area_resolution     → reference_resolution / entity_resolver
```

Unknown scenarios remain valid and fall back to their source scenario name plus `semantic_runtime`.

## What this does not prove

This is still not production trajectory evidence.

The source is an existing training/target corpus. The missing half is the deployed or benchmarked Agent's **actual** delta for the same turn.

M3 closes only when at least one real Agent execution stream is paired with these targets and StrataLoop reports observed failure rates, not assumed ones.
