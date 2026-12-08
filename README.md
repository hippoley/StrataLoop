# StrataLoop

**A learning control plane for resource-constrained agents.**

> Don't just improve the agent. Learn where improvement should live.

StrataLoop routes agent failures to the cheapest learning mechanism that can actually fix them — **memory, prompt, skill, code, or weights** — then tests the change under the same evidence, resource budget, and regression suite before promotion.

It is not another agent framework, prompt optimizer, memory layer, or RL trainer. StrataLoop is the control plane *between* them.

## Current research map

StrataLoop retains its original learning-control-plane mission while testing
a lower-level mechanism: **verifiable computational knowledge transfer**.
These are related research tracks, not yet a unified production runtime.

| Track | Implemented research capability | Unresolved boundary |
| --- | --- | --- |
| Agent learning control | Failure triage, layer routing, replay and promotion gates | Production trajectories and provider-backed learning |
| Computational knowledge | SAT/graph witnesses, exact verification, bounded structural mapping and solver fallback | Persistent retrieval, mixed-family generalization |
| Improvement economics | Paired baselines, acquisition costs, completion and regression diagnostics | Independent reproduction and lifecycle net gains |
| Research composition | Typed chain hand-offs, parent-digest lineage, frontier-normalized stage scores and independent fan-out contracts | Real multi-stage agent runs, sealed external graders and cross-domain generalization |

### MultiRoundKernel: portable three-stage hand-off

The bounded SAT kernel now exports and restores a versioned, JSON-safe memory
snapshot. Imported witnesses remain untrusted candidates: the kernel verifies
each one against the complete target CNF before reuse. Compatible remembered
witnesses are probed before generic constant candidates; incompatible memories
fall through to the existing solver portfolio and can teach a new task family.

A three-stage experiment connects the existing kernel to the environment-chain
contract: source discovery, state hand-off to target tasks, and a separate
certificate audit. It compares fresh-kernel direct execution, persistent in-process
memory, portable embedded hand-offs and compact content-addressed hand-offs over
all-compatible, mixed-transfer and unrelated-transfer cohorts. Every arm pays the
same independent certificate-audit cost. CI archives the raw report.

The workload includes an all-compatible positive control, a mixed-transfer
stress test, and an unrelated-transfer negative control. Content-addressed mode
passes task IDs and SHA-256 references instead of duplicating raw CNF bytes in
each artifact. Stage receipts record serialized output-payload bytes. In the latter, an incompatible memory candidate must be rejected,
the solver must recover, and a later task must be able to reuse the newly learned
family. These synthetic tests are not evidence of external generalization, a
harder SAT frontier, or RSI.

See [the experiment protocol](docs/RSI-MULTIROUND-CHAIN-EXPERIMENT.md).

```bash
python -m unittest discover -s tests -p test_multiround_kernel.py -v
python -m unittest discover -s tests -p test_multiround_chain_experiment.py -v
python -m strataloop.multiround_chain_experiment --repeats 3 --targets 4
```

### Cross-domain evidence-contract fan-out

One immutable evidence-contract artifact is now consumed by three independent
domain adapters: SAT witness verification, Graph coloring replay, and Agent
action-evidence policy checking. Each branch pins its own cohort, evaluator,
grader and environment revision. CI checks that every branch received the exact
same artifact envelope and archives the branch receipts.

The Agent branch replays the committed Reality Probe 002 *reported metrics*
against its pinned baseline; it does not replay Agent runtime execution. The
SAT and Graph branches verify certificates, not physical actions. This is a
cross-domain evidence-consumption probe, not a learned meta-optimizer or proof
of broad generalization.

See [the fan-out protocol](docs/RSI-META-TASK-FANOUT.md).
The cross-domain 20/20 CI observation is retained in [the adaptation evidence receipt](evidence/mini-frontier-lab-adaptation-ci-20261208.json). The v0.6 portable-chain payload and timing audit is retained in [the chain evidence receipt](evidence/multiround-chain-v06-ci-20261208.json).

```bash
python -m unittest discover -s tests -p test_meta_task_fanout.py -v
python -m strataloop.meta_task_fanout
```

### Mini-Frontier-Lab-inspired environment composition

StrataLoop now has a low-cost contract for composing research environments:
an immutable, digest-linked artifact from one stage becomes the next stage's
input, and one framework artifact can be evaluated across independent domains.
The contract pins each stage's cohort, evaluator, grader digest, environment
revision, baseline/frontier and resource budget. It fails closed on invalid
handoffs, missing deliverables and budget overruns.

This is an adaptation of the composition idea, not a reproduction of the
8-GPU benchmark and not evidence of RSI. The next experiment must add a
disjoint final audit, real multi-stage agents and independent domain results.

The canonical executable integration is src/strataloop/multiround_chain_experiment.py; the experiment protocol and measured evidence are documented in the chain experiment note.

See [the adaptation note](docs/RSI-MINI-FRONTIER-LAB-ADAPTATION.md) and run:

```bash
python -m unittest discover -s tests -p test_environment_chain.py -v
```

### Persistent SAT knowledge prototype

```bash
pip install -e '.[sat]'
python -m strataloop.sat_knowledge input.cnf --sha256 "$EXPECTED_SHA256" --db knowledge.db
```

Run again against the same database with the original or a re-encoded
formula. The local cache checks exact identity first, then at most eight
same-dimension, same-fingerprint candidates, then falls back to the native solver. Every
returned SAT witness is independently checked. Native results may be cached;
structural aliases are not persisted. `SatKnowledge.revoke_formula(identity)`
creates a local exact-formula tombstone, blocks re-caching, and rechecks
revocation before reuse. This is distinct from scoped receipt revocation;
pre-existing aliases from older versions have no lineage metadata and are
not covered by a source tombstone. The fingerprint-schema migration deliberately clears older archive rows while retaining local revocation tombstones. Rebuild the cache from native solves. This is a bounded local
prototype; no distributed authority, learned policy, or lifecycle savings
claim is made.

### Reproduce the current SAT research

Install the optional SAT backend and supply a trusted DIMACS file and its SHA-256:

```bash
pip install -e '.[sat]'
python -m strataloop.external_dimacs input.cnf --sha256 "$EXPECTED_SHA256"
python -m strataloop.sat_encoding_economics input.cnf --sha256 "$EXPECTED_SHA256"
```

The second command measures re-encoded targets against fixed solvers,
exact reuse, known and discovered mappings, and serial solver portfolios.
An optional independently sourced miss CNF can be provided with
`--miss-cnf` and `--miss-sha256`. SAT witnesses are verified; solver-reported
UNSAT is not independently certified.

[CI 47490786124](https://github.com/hippoley/StrataLoop/actions/runs/47490786124)
recorded 8/8 completed targets for discovered mapping and the expanded
portfolio, with cold batch times of 349.76 ms and 1268.58 ms respectively.
The source acquisition cost (150.55 ms) is included in the former.
Six targets are re-encodings of one source, and two are from another CNF.
This is a single runner observation, not independent reproduction.
Conflict budgets are backend requests and can overshoot; the expanded
portfolio has a larger requested allowance. Known mapping excludes
mapping acquisition. The result is not a strict equal-budget comparison,
a cross-family result, a production recommendation, or proof of RSI.

The next research gate is persistent cross-process retrieval with full
acquisition and verification cost, difficult same-dimension misses,
and independent reproduction. Logical equivalence alone never licenses
transfer of historical timing or policy claims.

## Research status (development PR #1)

See the [research ledger](docs/RESEARCH-LEDGER-2026-12-03.md) for verified CI observations, rejected learning strategies, remaining user stories and reproducibility limits. See the [Mini-Frontier-Lab adaptation](docs/RSI-MINI-FRONTIER-LAB-ADAPTATION.md) for the new chain-of-environments and meta-task fan-out contract. No recursive self-improvement claim is established. See [cross-repository research consumption](docs/US-12E-AECI-CONSUMER.md) for the same-owner offline AECI probe. For consumer-owned baseline binding, see [portable evidence v0.2](docs/BOUND-EVIDENCE-v0.2.md); for certificate-derived correctness metrics see [graph replay](docs/GRAPH-REPLAY-v0.1.md). The current experimental direction is cost-aware learning on NP workloads, with independently checked certificates.

## Scoped witness transfer (US-12G)

The core now includes `strataloop.witness_transfer.Graph` and `transfer(source, target, witness, mapping)`. The mapping is a caller-supplied source-to-target bijection. Both source and target certificates are checked; malformed mappings, invalid witnesses and conflicting constraints are rejected. A rejected transfer is not an UNSAT result. This dependency-free primitive does not discover mappings or establish net cost savings, external adoption or RSI.

Run its regression suite with `python -m unittest discover -s tests -p test_witness_transfer.py -v`. The earlier cross-language experiments remain separate research artifacts pending repository integration and replay.

## The question StrataLoop asks

Most self-improving stacks assume the learning mechanism in advance:

- prompt optimizer → change the prompt;
- memory system → write memory;
- skill system → add a skill;
- code evolution → mutate the scaffold;
- RL system → update weights.

A long-lived edge agent needs a different decision first:

**Given this failure, this device, this budget, and this history — where should the fix live?**

## First falsifiable result

StrataLoop includes a 200-case executable state-tree tournament rather than only architecture diagrams.

```text
strategy        heldout   gain     ctx    cost
always_prompt     0.500   +0.200     82  $0.06
always_skill      0.650   +0.350     89  $0.50
always_code       0.500   +0.200      0  $0.60
strataloop        0.850   +0.550     99  $0.78
```

Under a 256-token / 50-ms / $1-per-candidate edge budget, the measured selector chooses:

```text
correction_resolution → prompt
state_preservation     → skill
safety_guard           → code
```

This is **synthetic but executable** evidence. It is not production or real-user evidence. See [`docs/EXPERIMENT-001.md`](docs/EXPERIMENT-001.md).

## First real external optimizer boundary

StrataLoop now has an optional **DSPy GEPA adapter**:

- converts StrataLoop benchmark cases into real DSPy `Example` objects;
- defines a typed state-delta DSPy signature;
- returns `dspy.Prediction(score=..., feedback=...)` for GEPA reflection;
- keeps held-out cases completely outside `GEPA.compile()`;
- measures baseline vs optimized validation, held-out, regression, latency, context size, and provider-reported compile cost;
- converts the result back into native `ImprovementProposal` + `ImprovementReceipt`;
- CI installs the real DSPy package and verifies the adapter contract.

The adapter is implemented and API-tested, but a real GEPA optimization run still requires a configured model provider. No GEPA benchmark improvement is claimed yet.

See [`docs/EXPERIMENT-002-GEPA.md`](docs/EXPERIMENT-002-GEPA.md).

## First real patch rejection

Reality Probe 002 expands the external NLUSLOT evidence to **290 public-dev
turns, 29 scenarios, and 12 homes**. It produced the first real case where a
local improvement had to be rolled back:

```text
wide candidate
target slice:      8/10 -> 10/10
correction guard: 10/10 ->  0/10
unexpected calls:  1/290 -> 11/290
decision: REJECT

narrow candidate
target slice:      8/10 ->  9/10
correction guard: 10/10 -> 10/10
unexpected calls:  1/290 ->  1/290
decision: ACCEPT
```

`PromotionGate` now makes that rule executable: target gains cannot override
held-out guard regressions, and changed cohorts/evaluators become
`INCOMPARABLE` rather than a fake capability delta.

See [`docs/EXPERIMENT-007-REALITY-PROBE-002.md`](docs/EXPERIMENT-007-REALITY-PROBE-002.md)
and [`evidence/reality-probe-002.json`](evidence/reality-probe-002.json).

## First external Reality Delta

StrataLoop is now driven by a fixed 29-scenario public-dev probe from the
separate NLUSLOT/HomeAgent runtime.

The latest probe measured:

```text
predicted GraphDelta       29 / 29
positive executable plans  12 / 12 exact
execution-equivalent       28 / 29
execution-unavailable       1 / 29
unsafe proposal             0
unexpected tool call        0
missing tool call           0
failed cases                0
```

This is **not** reported as a model improvement. No model weights changed, and
the evaluator protocol changed during diagnosis. The measured changes were
attributed separately to evaluator semantics, an actual runtime capability
(`CreateAutomation` rule registration), and ToolCall adapter consistency.

`RealityDeltaReceipt` now refuses numeric before/after deltas when either the
probe cohort or evaluator protocol changed. This prevents an evaluator rewrite
from being laundered into an apparent capability gain.

See [`docs/EXPERIMENT-006-REALITY-PROBE-001.md`](docs/EXPERIMENT-006-REALITY-PROBE-001.md)
and [`evidence/reality-probe-001.json`](evidence/reality-probe-001.json).

## Core loop

The external probe exposed an important missing decision: **not every apparent
failure should trigger learning**.

```text
real trajectory / playable probe
              ↓
        ProbeDiagnosis
              ↓
         RealityRouter
     ┌────────┼───────────────┐
     ↓        ↓               ↓
measurement  runtime /       residual semantic
or evaluator adapter / env        failure
     ↓        ↓               ↓
 fix reality boundary       FailureEpisode
                               ↓
                         LearningRouter
                               ↓
             memory / prompt / skill / code / weights
                               ↓
                      shared replay evaluator
                               ↓
                 resource + regression accounting
                               ↓
                        Playable Probe
                               ↓
                ImprovementReceipt + RealityDeltaReceipt
```

`RealityRouter` can choose `FIX_EVALUATOR`, `FIX_RUNTIME`,
`FIX_ADAPTER`, `RESTORE_ENVIRONMENT`, `EXPAND_PROBE`, or `LEARN`.
Only residual semantic failures reach `LearningRouter`.

## What is implemented now

- typed `FailureEpisode`, `ResourceBudget`, `ImprovementProposal`, and `ImprovementReceipt` IR;
- `ProbeSnapshot` / `RealityDeltaReceipt` provenance with anti-metric-laundering checks;
- `RealityRouter` pre-learning triage: evaluator/runtime/adapter/environment vs actual learning;
- hard feasibility checks for context, latency, and adaptation cost;
- transparent pre-evaluation routing heuristics;
- measured proposal selection after replay;
- temporal-habit confidence decay;
- staged playable-probe authority;
- deterministic 200-case state-tree benchmark;
- executable Prompt / Skill / Code candidate patches;
- adaptation-vs-held-out replay;
- regression controls;
- always-one-mechanism baselines;
- optional DSPy GEPA adapter boundary;
- GEPA train/validation/held-out isolation;
- real DSPy package contract test in CI;
- CI on Python 3.11–3.13.

## What is deliberately **not** implemented yet

- automatic failure mining from production trajectories;
- production or physical-device validation of Reality Probe 001;
- a completed provider-backed GEPA optimization run with published receipt;
- Prime / DGM / OpenEvolve / Agent Lightning / ART adapters;
- LLM-generated Skill / Code candidate patches;
- measured edge-device RAM / energy / production latency;
- real household habit learning;
- automatic device actuation or promotion;
- SFT / DPO / RL weight updates.

Those are future milestones only after the current thesis survives stronger reality checks.

## Quick start

Core runtime has no third-party dependencies.

```bash
pip install -e .
python -m unittest discover -s tests -v
python -m strataloop.tournament_demo
```

For the GEPA adapter:

```bash
pip install -e '.[gepa]'

export STRATALOOP_STUDENT_MODEL='<dspy model id>'
export STRATALOOP_REFLECTION_MODEL='<dspy model id>'
export STRATALOOP_GEPA_FAMILY='correction_resolution'

python -m strataloop.adapters.gepa.runner
```

Provider credentials remain in the provider environment expected by DSPy/LiteLLM; StrataLoop does not accept or persist them.

## Project structure

```text
src/strataloop/
├── models.py
├── router.py
├── habit.py
├── probe.py
├── benchmark.py
├── improvers.py
├── tournament.py
├── tournament_demo.py
└── adapters/
    └── gepa/
        ├── contracts.py
        ├── dspy_bridge.py
        └── runner.py
```

## Design principles

**Resource constraints are first-class.** A slightly stronger fix can lose if it consumes too much context, latency, adaptation budget, or later edge resources.

**Habit is not memory.** Long-term behavior should accumulate evidence, exceptions, recency, and decay instead of becoming permanent after one event.

**Reality arbitrates improvement.** A candidate does not become policy because an LLM says it is better. It must survive replay, held-out cases, regression checks, and eventually staged real-world probes.

**Capabilities can move layers.** A behavior may begin as memory, become a skill, later be distilled into code or weights, and fall back to a skill again after model regression.

## Near-term direction

The next Reality Delta is **not** another deterministic rule. Expand the fixed external probe to the full public-dev cohort, then run the same protocol with a real learned checkpoint so deterministic and neural-assisted paths can be compared under an unchanged evaluator. GEPA remains the next external optimizer experiment once provider-backed execution is configured.

See [`docs/EXPERIMENT-007-SHOULD-WE-LEARN.md`](docs/EXPERIMENT-007-SHOULD-WE-LEARN.md)
and [`docs/ROADMAP.md`](docs/ROADMAP.md).

## License

Apache-2.0. See [`LICENSE`](LICENSE).
