# StrataLoop

**A learning control plane for resource-constrained agents.**

> Don't just improve the agent. Learn where improvement should live.

StrataLoop routes real agent failures to the cheapest learning mechanism that can actually fix them — **memory, prompt, skill, code, or weights** — then validates the change with reversible probes before promotion.

It is not another agent framework, prompt optimizer, memory layer, or RL trainer. StrataLoop is the control plane *between* them.

## Why

Most self-improving agent stacks optimize one layer at a time:

- prompt optimizers mutate instructions;
- memory systems persist episodes;
- skill systems package reusable procedures;
- code-evolution systems mutate scaffolds;
- RL systems update model weights.

Real long-lived agents need a different question answered first:

**Given this failure, this device, this budget, and this history — where should the fix live?**

StrataLoop makes that decision explicit, testable, reversible, and auditable.

## Core loop

~~~text
real trajectory
      ↓
FailureEpisode
      ↓
LearningRouter
      ↓
┌────────┬────────┬───────┬──────┬─────────┐
memory   prompt   skill   code   weights
└────────┴────────┴───────┴──────┴─────────┘
      ↓
Playable Probe
shadow → suggest → reversible action → promote
      ↓
held-out replay + resource accounting
      ↓
ImprovementReceipt
      ↓
promote / reject / rollback
~~~

## What makes StrataLoop different

### 1. Resource constraints are first-class

Every adaptation is evaluated against a budget:

~~~text
tokens · RAM · latency · energy · privacy · user friction
~~~

A +7% prompt patch that adds 1,800 tokens can lose to a +6% skill that costs 120 tokens.

### 2. Habit is not memory

StrataLoop represents slow-changing behavior as temporal hypotheses with evidence, counter-evidence, confidence decay, and explicit exceptions.

### 3. Learning happens through playable probes

A candidate does not jump directly into production. It earns authority through staged reality contact:

~~~text
observe → shadow → suggest → reversible action → promote
~~~

### 4. Capability promotion

A useful behavior can migrate between layers as evidence accumulates:

~~~text
experience → memory → prompt → skill → scaffold → training data → weights
~~~

If a new model regresses, the path can reverse temporarily via a skill or prompt hotfix.

### 5. Improvement receipts

Every promoted change should be able to answer:

- what failed?
- what hypothesis was tested?
- what changed?
- what did it cost?
- did held-out cases improve?
- did unrelated behavior regress?
- can we roll it back?

## Quick start

Requires Python 3.11+ and no third-party runtime dependencies.

~~~bash
pip install -e .
python -m strataloop.demo
python -m unittest discover -s tests -v
~~~

From a source checkout without installing:

~~~bash
PYTHONPATH=src python -m strataloop.demo
PYTHONPATH=src python -m unittest discover -s tests -v
~~~

## Example decision

A home agent receives:

~~~text
"Keep the living-room AC on. Turn on the bedroom one too, at 23°C."
~~~

The agent incorrectly replaces the existing living-room state.

StrataLoop can classify the failure as repeated, procedural, reversible, and local to the state-transition policy. Under a tight edge budget it can prefer a compact skill patch over a large prompt patch or an expensive weight update.

~~~text
FailureEpisode
  class = state_preservation
  recurrence = 0.72
  reversibility = high
  edge_budget = tight

→ route: SKILL
→ probe: SHADOW
→ held-out replay
→ receipt
~~~

## Architecture

~~~text
src/strataloop/
├── models.py      # typed IR: failures, budgets, proposals, receipts
├── router.py      # baseline learning router
├── habit.py       # temporal habit evidence + confidence decay
├── probe.py       # staged playable-probe policy
└── demo.py        # runnable end-to-end example
~~~

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the design contract and [`docs/ROADMAP.md`](docs/ROADMAP.md) for the reality-first roadmap.

## Near-term adapters

StrataLoop is deliberately optimizer-agnostic. Planned adapters are treated as competing learning mechanisms, not dependencies:

- GEPA / DSPy → prompt/textual-policy proposals
- Prime-style refinement → memory/skill proposals
- DGM / OpenEvolve → scaffold/code proposals
- Agent Lightning / ART → policy/weight proposals
- human operator → explicit intervention proposals

## Project status

**v0.0.1 — executable thesis.**

The current code proves the IR and routing contract. It does **not** claim that the baseline router is intelligent. The first real milestone is empirical: on a fixed adaptation budget, a routed mix of mechanisms must beat always using one mechanism on held-out failures.

## License

Apache-2.0. See [`LICENSE`](LICENSE).
