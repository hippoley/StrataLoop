# Graph certificate replay v0.1

Consumer owns the policy and exact cohort bytes. Producer supplies only
task IDs and colorings. Replay checks cohort SHA-256, validates graph
structure, enforces unique task/result IDs, and recomputes completion,
missing and invalid certificates. No candidate-reported aggregate metric
is trusted. Missing results and invalid witnesses reject; unknown or
duplicate IDs invalidate the report.

CLI: python -m strataloop.graph_replay --policy POLICY --tasks TASKS --results RESULTS

This is offline mathematical certificate checking, not independent
execution of an algorithm, timing verification, signed provenance, or
proof of how a witness was found. The policy must be trusted separately.
No promotion or publication. The 1 MB document limit is inherited from
bound_evidence; larger cohorts need chunking. Next consume real graph
experiment artifacts and add an external repository integration.
