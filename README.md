# StrataLoop

**A learning control plane for resource-constrained agents.**

> Don't just improve the agent. Learn where improvement should live.

StrataLoop routes agent failures to the cheapest learning mechanism that can actually fix them — **memory, prompt, skill, code, or weights** — then tests the change under the same evidence, resource budget, and regression suite before promotion.

It is not another agent framework, prompt optimizer, memory layer, or RL trainer. StrataLoop is the control plane *between* them.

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

StrataLoop now includes a 200-case executable state-tree tournament rather than only architecture diagrams.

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

This is **synthetic but executable** evidence. It is not production or real-user evidence. See [`docs/EXPERIMENT-001.md`](docs/EXPERIMENT-001.md) for the benchmark, assumptions, and limitations.

## Core loop

```text
real trajectory
      ↓
FailureEpisode
      ↓
Candidate improvers
      ↓
┌────────┬────────┬───────┬──────┬─────────┐
memory   prompt   skill   code   weights
└────────┴────────┴───────┴──────┴─────────┘
      ↓
shared replay evaluator
      ↓
resource + regression accounting
      ↓
LearningRouter.select(...)
      ↓
Playable Probe
observe → shadow → suggest → reversible action → promote
      ↓
ImprovementReceipt
```

## What is implemented now

- typed `FailureEpisode`, `ResourceBudget`, `ImprovementProposal`, and `ImprovementReceipt` IR;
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
- CI on Python 3.11–3.13.

## What is deliberately **not** implemented yet

- automatic failure mining from production trajectories;
- real GEPA / Prime / DGM / OpenEvolve / Agent Lightning / ART adapters;
- LLM-generated candidate patches;
- measured edge-device RAM / energy / latency;
- real household habit learning;
- automatic device actuation or promotion;
- SFT / DPO / RL weight updates.

Those are future milestones only after the current thesis survives stronger reality checks.

## Quick start

Requires Python 3.11+ and no third-party runtime dependencies.

```bash
pip install -e .
python -m unittest discover -s tests -v
python -m strataloop.tournament_demo
```

## Project structure

```text
src/strataloop/
├── models.py          # shared improvement IR + budgets + receipts
├── router.py          # heuristic routing + measured proposal selection
├── habit.py           # temporal habit evidence decay
├── probe.py           # staged authority / playable probes
├── benchmark.py       # executable 200-case state-tree benchmark
├── improvers.py       # prompt / skill / code candidate generators
├── tournament.py      # replay, comparison, receipts, strategy evaluation
└── tournament_demo.py # reproducible Experiment 001 report
```

## Design principles

**Resource constraints are first-class.** A slightly stronger fix can lose if it consumes too much context, latency, adaptation budget, or later edge resources.

**Habit is not memory.** Long-term behavior should accumulate evidence, exceptions, recency, and decay instead of becoming permanent after one event.

**Reality arbitrates improvement.** A candidate does not become policy because an LLM says it is better. It must survive replay, held-out cases, regression checks, and eventually staged real-world probes.

**Capabilities can move layers.** A behavior may begin as memory, become a skill, later be distilled into code or weights, and fall back to a skill again after model regression.

## Near-term direction

The next meaningful step is not another abstraction. It is replacing one synthetic improver/failure family with a **real external improver and real state-tree trajectories** while leaving the evaluator and receipt contract unchanged.

See [`docs/ROADMAP.md`](docs/ROADMAP.md).

## License

Apache-2.0. See [`LICENSE`](LICENSE).
