# Related graph headroom probe

References: Brelaz DSATUR (1979), https://doi.org/10.1145/359094.359101 ;
Barba et al., Dynamic Graph Coloring, https://doi.org/10.1007/s00453-018-0473-y ;
Solomon and Wein, Improved Dynamic Graph Coloring,
https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ESA.2018.72 .
These establish substantial prior art; no novelty claim for reuse or repair.

Compare fresh Glucose3 (including encoding), native DSATUR-style greedy
with SAT fallback, verified previous-color reuse with the same fallback,
and bounded local recoloring repair with the same fallback. All enforce
three colors and verify every returned solution inside the timed arm.
Stable (one edge replacement), drift (20 replacements), independent
(new planted partition) streams; three seeds per regime, 32 tasks, four
rotated repetitions. Hidden labels never supplied to solvers. Record
completion, reuse hits, SAT calls, recoloring, raw time and witnesses.
The repair algorithm is a simple baseline, not state of the art.
No independent hard benchmark, peak memory or hard time limit. No RSI
claim. Generator cost excluded equally. Stop if no practical headroom.
