# Contributing

StrataLoop is intentionally narrow at this stage. Contributions are most useful when they provide **evidence about the learning-control problem**, not when they add generic agent-framework features.

High-value contributions:

- a real failure episode with a reproducible expected outcome;
- an adapter that emits a typed `ImprovementProposal`;
- a held-out evaluator;
- a counterexample showing the router made the wrong learning choice;
- a resource measurement (context, latency, RAM, energy, cost);
- a replay demonstrating regression or transfer.

Before adding a major subsystem, open an issue describing the Reality Delta it is expected to create.
