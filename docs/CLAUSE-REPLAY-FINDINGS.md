# Clause replay: negative result on external uf250

2026-12-04. Source: jayelm/satyrs @ 753a7ca1944100a5dd56b4de9a9980cb878e2a9a, tests/uf250-01.cnf.
Producer: b9d5e744eb9097621fb25d539524454f8f4b6e15.
CI: https://github.com/hippoley/StrataLoop/actions/runs/47313824852/job/144975647289

All 18 source/target SAT witnesses verified. All 32 proposed clauses per repeat accepted by target RUP (96 acceptances, not necessarily unique).
Shared reference setup: 142734200 ns, excluded from arm costs. Target restriction selected from reference witness.

| Arm | Total median ns | Target conflicts | Target decisions | Target propagations |
|---|---:|---:|---:|---:|
| fresh | 154887667 | 1669 | 2060 | 73117 |
| incremental | 142531060 | 0 | 51 | 251 |
| portable | 315501265 | 7517 | 8959 | 341797 |

Portable net saving relative to best fixed arm: -172970205 ns.
Target search statistics identical across three repeats within each arm.
Do not promote the first-32 short-clause replay strategy in this scope.
Logical entailment is not sufficient for search utility.
Native incremental is the strongest measured arm, but the witness-compatible
restriction makes this a favorable case for retaining source state. A portable
witness-only arm is a missing control: it may solve the target simply by
checking the source assignment. Test that control before tuning clause selection.
No claims about all instances, independently authenticated timings, or RSI.
