# External SAT frontier: first measured cohort

2026-12-04. Research-only negative result, not an RSI claim.

- Source: AlexanderV/LogicalOptimizer @ 056788e0e65bc33403d877856b7990f749062a7e, SatCorpus uf075 through uf125 (ten planted 3-SAT instances, not original SATLIB).
- Producer: StrataLoop f96a4a46713f3b2ef46d6b5b05210daf5f06a824.
- CI: https://github.com/hippoley/StrataLoop/actions/runs/47306343951/job/144950211635
- All 90 runs returned verified SAT; no excluded inputs.
- Costs are reported wall-clock medians in nanoseconds, not authenticated or independently remeasured.

| Variables | g3 | m22 | g4 |
|---:|---:|---:|---:|
|75|1046930|756493|1055646|
|80|595269|569581|609707|
|90|1811007|939006|1784096|
|95|717079|696150|680210|
|100|857232|794565|846212|
|105|1682615|1684910|1674290|
|110|2913541|2933749|2916447|
|115|1613215|1756114|1619867|
|120|2583340|2133454|2616732|
|125|1532934|1709927|1526231|

Best fixed m22: 13,973,949 ns. Retrospective oracle: 13,600,586 ns.
Descriptive headroom: 373,363 ns (2.67185%), 37,336.3 ns per instance.
This is not a statistical upper bound on future performance. With only three
repeats and same-sample oracle selection, noise can inflate apparent headroom.

Decision: defer complex selector training on this cohort; retain it as a
third-party integration smoke benchmark. Do not infer that algorithm
selection is generally unprofitable. Next evidence should be a pinned,
harder independent corpus, with prespecified split and resource limits.
No automatic dispatch or promotion. RSI remains unverified.
