# US-10B mixed assumption reuse placement

Compare native incremental, always validated cache, same-assumptions
heuristic and online hit estimator with forced exploration. All use the
same native solver, and elapsed time includes routing and verification.
Three new deterministic seeds (101,203,307), 192 instances per seed,
eight rotated trials per arm. No regime label is given to the router.
The task generator still isolates changing assumptions from base clauses,
so equality is a particularly strong simple heuristic. This is a calibration
experiment, not blind held-out evaluation. The online estimator observes
hits only on attempted reuse and does not optimize measured cost directly.
No RSI claim. Do not promote unless online beats the strongest simple
baseline on genuinely unseen structures with cost accounting.

CI #89 evidence: stable median native 1643755 ns, old cache 1832914 ns,
single check 1100563 ns; drift 1719426,2350608,2414161; independent
2028212,2052467,2046468. Source job 143283224557, artifact 15579353597,
archive digest ec0f26706ceedb860a33c67854f2961d91da129ee3ddcfacee993f322c9e0fde.
These are log observations, not independently downloaded archive bytes.
