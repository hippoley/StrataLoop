# Portable evidence consumer v0.1 (experimental)

US-04 / US-12: separate consumer-owned acceptance policy from candidate-reported metrics. No provider, model or network required.

From an installed checkout:
```sh
python -m strataloop.portable_evidence --policy examples/portable_evidence/policy.json --evidence examples/portable_evidence/evidence.json
```

The examples are synthetic. Exit 0 means reported metrics satisfy the supplied policy; nonzero means reject, incomparable or invalid. Policy pins cohort, evaluator and sample count; target requires positive gain; at least one regression guard is mandatory. Duplicate keys, nonfinite values and unknown fields fail closed.

The caller must obtain the policy from a trusted channel. Neither identifiers nor metric values are authenticated. This does not prove execution, resource accounting, dataset content identity, statistical significance or authorize promotion. Independent artifact verification and per-instance cost receipts remain open. Do not publish internal data or claim external adoption.

Tests: python -m unittest discover -s tests -p test_portable_evidence.py -v
