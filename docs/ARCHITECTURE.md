# Architecture

StrataLoop separates live execution from learning authority.

## Runtime plane

The existing agent remains responsible for task execution. StrataLoop should not require a framework rewrite.

Inputs into the learning plane are normalized as `FailureEpisode` objects with evidence references, recurrence, risk, reversibility, and resource constraints.

## Learning plane

The learning router chooses a mechanism class, not a vendor:

- `memory`
- `prompt`
- `skill`
- `code`
- `weights`

Providers are adapters behind those mechanism classes. A future system may run several providers in parallel and compare proposals under one evaluator.

## Probe plane

Authority grows gradually:

1. `OBSERVE` — collect evidence only.
2. `SHADOW` — predict an action without affecting the environment.
3. `SUGGEST` — ask for explicit confirmation.
4. `REVERSIBLE_ACTION` — take bounded action with rollback.
5. `PROMOTE` — grant durable authority only after held-out validation.

## Capability promotion

The same capability may move across storage media as evidence grows:

~~~text
experience → memory → prompt → skill → code → training data → weights
~~~

This is not a mandatory linear pipeline. The control plane can skip layers or move backward after regression.

## Non-goals

StrataLoop is not trying to own:

- the base agent runtime;
- the foundation model;
- a single prompt optimizer;
- a single memory store;
- a single RL trainer;
- the evaluator implementation.

Its job is to make these mechanisms comparable under shared evidence, budgets, and promotion rules.
