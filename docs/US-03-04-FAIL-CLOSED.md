# US-03 / US-04: fail-closed improvement evidence

Status: candidate patch; test execution and review required.

- Missing optional measurements are allowed only when their budget dimension is unbounded.
- Negative, non-finite and boolean resource measurements cannot satisfy resource gates.
- Invalid or missing target/guard metrics must not promote a candidate; evaluator/cohort changes remain incomparable.
- Mixed environment and semantic failures conservatively restore environment first. Sample-level attribution remains open.
- These checks validate submitted evidence, not its authenticity or independent provenance.

Run: `python -m unittest discover -s tests -v`.

## Next experimental boundary (not implemented)

Use a frozen stream of related SAT instances, independent certificate checking, and identical compute budgets. Compare fresh solver, native incremental solver, fixed external reuse and adaptive learning placement. Account for discovery, verification, maintenance, timeouts and deployment. Only pursue deeper RSI if adaptive placement beats strong fixed baselines on held-out families. Preserve negative results. No public release, external adoption or originality claim follows from this patch.
