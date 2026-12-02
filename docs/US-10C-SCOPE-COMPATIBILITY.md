# US-10C: scope compatibility rather than more online tuning

CI #90 rejected the current online hit estimator: it achieved identical hits
to equality routing but made extra failed attempts and took longer on all
three median timings. Preserve the negative result in evidence/sat-adaptive-ci90.json.

New control varies subsets and signs of assumptions on a fixed SAT base.
Changed assumptions can remain compatible with a previous witness. Add a
cheap compatibility precheck and retain full certificate validation before
reuse. Compare against native, always-cache, equality and previous online
policy; all five use the same solver. Three new seeds and ten rotated trials.
This is a semantic control, not novelty or RSI. Base and assumptions remain
disjoint; no hard industrial benchmark, no independent replay. Timing
includes routing; do not infer general superiority. If compatibility
dominates, retain the simple rule and move research toward scoped evidence
and real application workloads, not increasingly complex SAT routers.
