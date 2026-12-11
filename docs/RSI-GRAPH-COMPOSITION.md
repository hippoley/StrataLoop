# Graph composition control

CI #103: incremental SAT wins 6/9 groups, local repair wins 3/9.
Preserve all logged raw timings in evidence/graph-incremental-ci103.json.
Rather than train another costly selector, compose witness reuse, bounded
local repair and persistent native search. Four arms: identical incremental
implementation, witness plus incremental, hybrid (repair only <=2 conflicting
edges), prior repair with fresh SAT fallback. New seeds, 64 tasks, eight
rotated repeats. All arms validate results and charge wall time including
initialization, synchronization, repair and cleanup. No future edges or
regime labels supplied. The threshold is investigator-chosen, not learned.
Lazy synchronization may omit edges observed only during valid witness hits;
when solving, every active edge is added and all known inactive edges disabled.
Test deletion, hit, conflicting replacement and reactivation.
No claim of algorithmic novelty, full memory accounting, external benchmark,
or recursive self-improvement. Compare completion before time. Stop growing
this synthetic graph experiment if composition cannot beat the strong baseline.
