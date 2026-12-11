# US-10: native incremental solver control

Install optional dependency: python -m pip install python-sat
Run: python -m strataloop.sat_incremental --repeats 3 > /tmp/incremental.json
Test: python -m unittest discover -s tests -p test_sat_incremental.py -v

Three arms: fresh Glucose3, native incremental Glucose3 with assumptions,
and the same incremental solver with a validated last-witness cache.
Stable, alternating assumption drift, and independent easy instances
are calibration controls. The shared 3-CNF is planted and small;
these are not difficult industrial tasks or a held-out generalization test.
The independent control uses unit clauses and is not matched in difficulty.
Timing includes construction, cache check, witness verification and cleanup;
excludes generation and serialization. Solver statistics are not total work.
Three rotated trial orders reduce but do not eliminate timing noise.
No fixed speedup threshold is asserted. No adaptive learning or RSI claim.

References: https://pysathq.github.io/docs/html/api/solvers.html
https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.SAT.2025.14

Next: pinned dependency, actual optional execution and frozen report,
matched nontrivial changing 3-CNF families, independent certificate checker,
then adaptive reuse vs best fixed strategy. Stop if no net benefit.
