# Related graph incremental control

CI #102 shows large conditional reuse benefits but lacks a native incremental
SAT comparator. Preserve its negative and positive observations in
evidence/related-graph-ci102.json. Next compare fresh SAT, verified reuse,
repair, and online Glucose3 activation-literal incremental SAT on new seeds.
No future edges are loaded. Inactive selectors are explicitly negated;
new selectors are allocated monotonically. Encoding, assumption construction,
witness checks and solver cleanup are included in elapsed time. The selector
database grows with seen edges; no compaction or memory accounting yet.
Four rotated repetitions across three regimes, three seeds, 32 tasks.
Correctness test removes and reactivates edges; union of two graphs in the
fixture is K4 and not 3-colorable, so stale active constraints are detectable.
No promotion, no novelty claim, no RSI proof. Stronger dynamic graph algorithms
and external workloads remain open. Compare completion before runtime.
