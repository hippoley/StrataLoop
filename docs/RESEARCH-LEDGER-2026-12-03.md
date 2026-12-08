# Research ledger — 2026-12-03

Development PR #1 only; main unchanged. This is an evidence index, not a release
or claim of RSI, novelty, production readiness or external adoption.

| Experiment | Observed outcome | Decision | Evidence |
|---|---|---|---|
| Native incremental #88 | cache slower on stable and drift | reject original cache | [receipt](../evidence/sat-incremental-ci88.json) |
| Cache ablation #89 | single-check stable benefit, drift penalty | conditional only | [protocol](US-10C-SCOPE-COMPATIBILITY.md) |
| Online router #90 | loses equality rule on all three seeds | reject | [receipt](../evidence/sat-adaptive-ci90.json) |
| Scope compatibility #91 | 7.60–8.84% lower median time than native in synthetic stream | retain calibration baseline | [receipt](../evidence/sat-scope-ci91.json) |
| Scoped consumer #93–94 | 13 semantic and 25 wire vectors across Python/Node | local conformance | [wire](SCOPED-SAT-WIRE.md) |
| Atomic consumption #95 | five SQLite tests pass | database-local only | [contract](US-12D-ATOMIC-CONSUMPTION.md) |
| Meta selection #96 | audit regression in two of three seeds | no promotion | [receipt](../evidence/meta-selection-ci96.json) |
| Genome #97 | 4.09–5.40x direct cost | reject | [receipt](../evidence/genome-ci97.json) |
| Amortization #98 | 6.67–16.05% net saving on three 128-task workloads | retain one-shot as comparator | [receipt](../evidence/amortization-ci98.json) |
| Learning gate #99 | 1.247s training; six buckets all disabled; 3.23x direct total cost | reject | [receipt](../evidence/learning-gate-ci99.json) |
| Graph coloring #100 | one-shot costs 12.51–15.54% more than direct | reject for this workload | [receipt](../evidence/graph-transfer-ci100.json) |
| Related graph #102 | conditional reuse/repair benefits; independent streams lose | retain as baseline; native incremental comparison needed | [receipt](../evidence/related-graph-ci102.json) |

| Graph incremental #103 | native incremental wins 6/9, repair 3/9 | retain strong native baseline | [receipt](../evidence/graph-incremental-ci103.json) |

| Graph composition #104 | witness + incremental improves related streams, independent within 1% | retain as baseline, stop synthetic tuning | [receipt](../evidence/graph-composition-ci104.json) |

| Historical archive #104 | downloaded ZIP digest matched; 18,432 certificates independently checked | certificate replay only | [receipt](../evidence/graph-archive-audit-ci104.json) |

| Cross-repository consumer | AECI Node verifier checks 18,432 historical certificates, 4 local tests pass | private same-owner data interoperability; no execution authority | [receipt](../evidence/aeci-consumption-ci104.json) |

## User-story status

US-01 partial fault attribution; US-02 synthetic placement evidence; US-03
budget checks, resource authenticity open; US-04 portable comparison and baseline byte binding implemented;
graph correctness replay implemented as a new candidate; execution replay and authenticity open; US-05 GEPA interface only; US-06 public-dev
trajectories, production evidence open; US-07 hardware measurements open;
US-08 longitudinal habits open; US-09 negative learned-weights result retained.
US-10 synthetic SAT controls passed, external hard benchmark open.
US-11 RSI not demonstrated. US-12A/B/C local conformance passed;
US-12D database-local consumption passed; US-12E same-owner offline cross-repository replay implemented and locally verified (AECI draft PR #54); production integration and US-12F non-author reproduction open.

RSI-01/02/03 bounded synthetic solver selection; RSI-04 finite genome evolution
executed with negative net return; RSI-05 gate learning executed with negative
net return; RSI-06 no recursive net benefit; RSI-07 external family/scale
transfer open; RSI-08 independent reproduction open.

## Next falsifiable step

Stop tuning the six-bucket gate and repeated portfolio selection on easy graphs.
Graph #100 was target-family recalibration, not source-trained transfer.
Next test reusable structural knowledge on related graph instances with a
native graph baseline; charge acquisition, adaptation, and verification.
Keep the threshold as a comparator, not a promoted policy. Require identical
completion and verified witnesses before time comparisons. No learning from
evaluation outcomes. Existing reports are CI log observations; archive hashes
where present are uploader-reported, not independently validated. No claim of
third-party reliance. No merge or publication authorized by this record.

## RSI-06 inherited discovery candidate

Six generations, three disjoint seed schedules, four rotated-order repetitions,
four arms (direct, exhaustive, frozen_pair, inherited). Inherited retains
per-solver completion counts, attempt counts and calibration elapsed time;
no deployment feedback is used for selection. All arms pay their search and
deployment costs. This remains finite portfolio selection, not novel algorithm
creation, and the candidate count does not decrease across generations.
No recursive net benefit or promotion is claimed before results are audited.
Raw reports are generated by CI; persistent cross-process learner recovery,
external hard benchmarks and independent reproduction remain open.

Run: `python -m strataloop.rsi06_inherited` with the SAT extra installed.

### RSI-06 result and budget follow-up

Run 47053446677 completed all seven jobs. Downloaded archive digest matched;
6,912 SAT certificates and reported medians were rechecked offline. Inherited
selection reduced median total cost versus frozen pair by 0.74–2.53% but cost
33–36% more than direct solving in every seed. Reject promotion. Timing
was not independently remeasured. See [audit receipt](../evidence/rsi06-inherited-ci-audit.json).

New `rsi06_budget` probe compares direct, inherited, fixed cadence and
adaptive budget over nine generations on new seeds. Two decisive calibration
wins (at least 10% faster than runner-up) allow bounded skipping, with periodic
rechecks. These thresholds are heuristic and uncalibrated; no guarantee of
net savings or robustness to distribution shifts. No deployment feedback or
production promotion. New results pending.

## Meta harness v0.1

Bounded task/meta policy experiment inspired by dual-level improvement and staged evaluation. The executable solver choice and candidate-generator breadth/direction are represented by immutable typed policies. Screening deduplicates solver candidates, validation uses separate cohorts, deployment and final audit do not update policy. Meta generator changes are heuristic reactions to screening/validation outcomes, not independently promoted meta improvements. Compare direct, frozen, task-only and meta arms; charge discovery, deployment and audit. Six stages, three seed groups, four rotated repetitions. No claim of reproducing any external paper, arbitrary program evolution, statistically significant gains or RSI. See `src/strataloop/meta_harness.py` and `tests/test_meta_harness.py`. Results pending.

### Meta harness v0.1 result and v0.2 paired promotion

Run 47057306776 completed nine jobs. CI-reported median total costs (ns, including final audit):

| seed | direct | frozen | task-only | meta |
|---|---:|---:|---:|---:|
| 8513 | 78035749.5 | 117988953.5 | 93157384 | 97226382.5 |
| 8527 | 86927547 | 124272222 | 100202820.5 | 107731788 |
| 8537 | 109643060 | 147908905 | 103094250 | 113851564 |

All deployment and audit cohorts completed. Meta lost to task-only in all three seeds. Reject v0.1 promotion. These are CI log observations, not independent timing or certificate replay.

v0.2 (`meta_promotion.py`) compares incumbent and challenger generators on two paired inner learning episodes, alternating execution order, then two disjoint validation episodes. Promotion requires complete deployment outcomes and >=5% measured episode savings on every pair. All search/validation cost remains in outer total. Direct, task-only, meta-frozen and meta-promoted controls use identical outer deployment/audit cohorts. The threshold is heuristic; meta mutations are still finite, manually defined, and selection cost can outweigh any savings. No external benchmark or recursive net benefit established. Eight contract tests include positive synthetic promotion and validation rejection; real SAT results pending.

### Meta promotion v0.2 negative result; exact evaluation reuse v0.1

Run 47058023329 passed ten jobs including eight meta-promotion tests. CI log medians (ns, including audit):

| seed | direct | task-only | meta-frozen | meta-promoted |
|---|---:|---:|---:|---:|
| 8617 | 90913101.5 | 97229164 | 440710031.5 | 498167036 |
| 8629 | 83280962.5 | 84608640 | 461225688.5 | 458990597 |
| 8641 | 102011953 | 112729838.5 | 580250500 | 596893746 |

All deployment and final audit tasks completed; zero accepted meta promotions in 72 promoted-arm attempts. Reject v0.2 as default. These are CI log observations, not independent timing replay.

New `meta_reuse.py` shares exact solver observations within one paired episode only, keyed by phase, solver, and task digest. Logical costs charge original measured solver time even on hits; physical outer wall includes lookup, digest, and orchestration. Shared samples are correlated and logical costs exclude orchestration. Selection and validation use separate local caches; deployment/audit are never cached. Four-arm experiment compares direct, task-only, unshared and shared on new seeds. Seven contract tests, results pending. This is common-subexpression elimination for a research workflow, not cross-generation learning or proof of RSI. No promotion of the mechanism without measured net benefit.

### Exact meta reuse result and component composition baseline

Run 47058457666 passed 11 jobs. CI log median wall times (ns):

| seed | direct | task-only | unshared | shared |
|---|---:|---:|---:|---:|
| 8713 | 102678395 | 119015494.5 | 667759067.5 | 513408098.5 |
| 8729 | 117471842 | 133253603 | 850586690 | 633259838.5 |
| 8741 | 127192620 | 120336706.5 | 632286331.5 | 479254737.5 |

401 cache hits across twelve shared trials. All deployment and audit tasks completed. Shared median cost improved 23–26% versus unshared but remained 3.77–5.39x direct. Retain only as a conditional optimization candidate; no promotion or RSI proof. CI log observations, no independent timing or certificate replay.

New component-composition baseline uses conventional connected-component decomposition, exact locally ordered component keys, bounded LRU storage and complete target witness checks. Four arms compare fresh native SAT, persistent SAT plus witness, decomposition without storage, and decomposition with storage. Three synthetic regimes include related relocated blocks, independent blocks, and connected graphs; three seeds, four rotated repetitions, 32 tasks per cohort. No isomorphism canonicalization, persistent cross-process knowledge or general NP complexity claim. Results pending.

### Component composition result and corrected lifetime experiment

Run 47059214607 passed 12 jobs and seven component tests. Related cohorts had 124/160 component cache hits per trial; cached median costs were 9.295, 7.151, 7.283 ms versus native 12.743, 11.501, 11.691 ms, but persistent SAT plus witness cost only 3.771, 2.718, 2.793 ms. Independent and connected cohorts had zero component cache hits. Reject default promotion. CI log observations only.

Confound: the v0.1 generator reused the same planted coloring (i mod 3) across blocks, even independent ones. Persistent witness reuse remained high. New component_lifetime.py draws fresh hidden colors for each new block and uses compatible spanning trees. Snapshot/reset/retained arms isolate knowledge lifetime and serialization costs; native and incremental remain strong controls. Snapshot restores validated bounded JSON bytes in the same process, not a true cross-process restart, and does not claim arbitrary isomorphism or RSI. Six contract tests; results pending. All historical negative results retained.

### Component lifetime result and bounded structural matching

Run 47059698661 passed all 13 jobs. Corrected workloads had zero whole-witness reuse across nine groups. Related cohorts retained 124 component hits vs 112 in reset; 36 vs 48 component solves. Median retained/reset/snapshot/incremental costs (ms): 8911 12.066/14.056/15.017/10.409; 8923 12.164/13.596/14.847/10.267; 8933 12.098/13.663/17.014/10.521. Snapshot cost exceeds reset in all three; incremental wins all nine. Reject default promotion; CI log observations, no independent timing replay.

Structural matching candidate: bounded adjacency-consistent backtracking, degree and neighborhood-degree invariants, no claim of novel graph isomorphism. See established NetworkX VF2++ and WL hashing documentation (https://networkx.org/documentation/stable/reference/algorithms/isomorphism.html and https://networkx.org/documentation/stable/reference/algorithms/graph_hashing.html). No NetworkX dependency or VF2++ reproduction here. Match budget counts candidate attempts, not full wall time; max 64 vertices, 256 attempts per lookup, eight candidates. Exact target certificate verification; unresolved matches fall back. Randomly permute all vertex IDs in corrected related/independent/connected workloads; do not expose permutations. Compare native, incremental, ordered cache and structural cache on nine cohorts, four repetitions. No cross-process persistence or recursive discovery claim. Seven new tests, real results pending.

### Structural matching result and mature-algorithm comparison

Run 47060220125 passed all 14 jobs. Related cohorts: 124/160 component hits and 36 solves in all trials, versus 160 solves in ordered cache. Median structural/ordered/incremental costs (ms): 9011 26.530/21.752/12.089; 9029 19.923/16.448/11.661; 9041 19.998/16.445/11.709. Structural matching is slower than ordered cache and incremental SAT on every related seed. Independent and connected cohorts had no hits. Reject default promotion. CI log observations only.

New structural_comparison.py adds pinned NetworkX 3.4.2 VF2++ and a cheap certificate proposal based on neighborhood-degree label buckets. The latter proposes a bijection without proving isomorphism, then validates the target coloring. This is not learned discovery; misses fall back to SAT. VF2++ is an optional experiment dependency, not a bounded-time replacement. Five test cases, nine cohorts, five rotated repetitions; results pending. See https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.isomorphism.vf2pp.vf2pp_isomorphism.html . No RSI or novelty claim.

### Mature matching comparison and scoped negative knowledge

Run 47061512669 passed 15 jobs. Related median costs (ms), incremental/bounded/VF2++/proposal: 9113 15.337/26.668/72.855/31.174; 9127 15.329/27.045/66.003/24.786; 9133 15.430/26.816/64.652/24.490. All tasks completed; bounded and VF2++ each hit 124/160 components, proposal 103–108/160. Reject all matching arms as default on these workloads. CI log observations only; not independent timing or certificate replay.

New negative_knowledge.py encodes finite paired cost findings, scope and manually named revision; unknown/conflicting evidence defaults to incremental SAT. Train on three new cohorts, freeze decisions and deploy on disjoint seeds. Report training plus deployment cost. This is a bounded offline strategy gate, not recursive discovery. Scope is a caller-declared constant, not independently verified workload classification; revision is a manual label, not a code digest. It does not yet consume historical receipts or persist findings across processes. No claim of eliminating exploration across generations. Six tests and new CI experiment pending.

### Historical evidence compiler and negative knowledge audit

Run 47063654731 passed 16 jobs. Negative knowledge chose incremental in all three training groups; deployment medians 43.564/44.108/43.923 ms versus incremental 43.127/43.766/43.668 ms. Including training, inherited costs 271.264/237.397/234.784 ms. Reject any RSI gain claim.

Downloaded original structural comparison artifact 15696053942 from run 47061512669. Local independent script recomputed ZIP SHA-256 (matches provider digest), nine cohort digests, 7200 valid coloring witnesses, 45 summary medians and reported counters across five modes. Each of bounded, proposal, VF2++ lost all 45 paired observations to incremental. Reported timings were not remeasured. No independent author or generalization claim.

New evidence_compiler.py validates a pinned archive, exact cohort/trial coverage, witness correctness, counters and summary medians. historical_evidence.py binds nine historical Git blob hashes and returns research-only avoidance hints if current files match. It never authorizes execution. Historical environment fingerprint unavailable; caller-supplied scope is not independently established; receipts are not signed; automatic research planner and cross-process durable registry remain open. Historical artifact expires 2027-03-03; CI retrieval depends on availability and token permissions. Six contract tests and historical replay job added; CI pending. No solver rerun required for historical receipt compilation.


### Portable MultiRound chain: cost boundary and unrelated-transfer control

Run 47969707988 completed 20/20 jobs. The archived v0.4 chain report was re-read
from the workflow artifact. Across three seeds and two synthetic regimes, all
direct, persistent and portable-chain audits passed.

- Persistent in-process memory used 1 solver call on all-compatible tasks and
  2 on mixed-transfer tasks, versus 5 direct calls. Its median wall time was
  about 20% lower than direct on all-compatible and about 11–15% lower on
  mixed-transfer.
- Portable export/restore used the same reduced solver-call counts but was
  4.3–41.1% slower than direct across the observed seed/regime medians, and
  29.5–72.7% slower than persistent memory. The spread is host/workload
  dependent; the small planted-unit-CNF workload is not an external benchmark.
- Decision: retain portable hand-off for provenance and isolation, but do not
  promote it as a performance optimization. Measure the break-even point on
  harder external tasks.

Next v0.5 adds an unrelated-transfer negative control: each target receives a
distinct non-constant satisfying assignment, so no previous witness should
transfer. Expected outcome is zero memory hits and solver fallback on every
target. This tests false-positive reuse and safe fallback; it does not measure
generalization. Results pending until the new CI artifact is audited.

Duplicate wrapper cleanup: use multiround_chain_experiment.py as the sole
SAT-chain integration. A second thin wrapper around the same kernel and
environment contract was removed to avoid parallel implementations.


### MultiRound chain v0.6: content-addressed hand-off cost reduction

Run 47973650001 completed 20/20 GitHub Actions jobs. The archived
multiround-chain-experiment v0.6 report was downloaded and its ZIP digest
matched the Actions upload log. Three seeds, three repeats, four targets,
three controlled transfer regimes and four arms (direct, persistent,
portable-embedded, portable-content-addressed) were evaluated.

- All 27 trials in each chain arm completed and passed independent certificate
  audit. Direct and persistent controls also passed all audits.
- Content-addressed hand-offs replace repeated raw-CNF payloads with pinned
  source/target ID + SHA-256 references resolved from the immutable local
  task manifest.
- Serialized output payload bytes fell 53.3–58.0% across regimes.
- Relative to embedded hand-offs, content-addressed wall time improved
  3.6–6.2% on all-compatible and mixed-transfer cohorts; unrelated-transfer
  timing was within approximately -1.4% to +3.0%.
- Content-addressed chain remained 7.0–7.7% slower than direct on
  mixed-transfer and 15.2–26.8% slower on unrelated-transfer. On the easy
  all-compatible fixture it was 1.1–2.4% faster than direct, a small synthetic
  observation, not a performance claim.
- Unrelated negative control: 36/36 target fallbacks, zero memory hits and
  zero false-positive reuse across nine chain trials.

Decision: retain content-addressed hand-offs as the smaller, safer composition
contract. Do not claim net speedup or external generalization. The resolver is
still local to the harness; remote object-store/network costs, authorization,
expiry/revocation and true cross-process reproduction remain open.

Evidence receipt: evidence/multiround-chain-v06-ci-20261208.json.
Artifact 16129311508; ZIP SHA-256
c53dcf063801db10dbb3bb89bf892564dcaa46f2ac179501413472deaef3f91f;
extracted report SHA-256
4d47680c799c88b75cb58dd07d1a02089b3bab5bc5be93c0ec532cbdc5108b3f.
