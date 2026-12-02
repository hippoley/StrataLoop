# RSI-01/02/03/04: bounded meta-selection probe

Four mature solver candidates, four generations, two candidate evaluations
per generation, separate deployment tasks, read-only final audit at larger
size. The adaptive learner changes its candidate ordering; the fixed learner
rotates a predetermined pair. Both charge search and deployment wall time,
including certificate checks and learner bookkeeping. Audit cost is separate.
Planted SAT only; no hard benchmark or UNSAT proof. Conflict budget is per
solve, not a hard wall-clock bound. Unknown results remain incomplete, never
successful. No proof of recursive improvement: ordering adaptation is an
algorithm-selection baseline, not autonomous modification of algorithm code.
Timing is noisy and no repeated trials yet. Do not promote from this probe;
compare fixed incumbent and strong selection methods, repeated paired runs,
external benchmark families, resource limits and independent audit before
claiming net benefit. CI #95 completed successfully before this change.
