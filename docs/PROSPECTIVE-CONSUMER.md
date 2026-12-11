# Prospective review consumer (experimental)

Run `python -m strataloop.prospective_review --policy policy.json --review review.json`.
No SAT or model provider dependency. The consumer supplies a separately trusted
manifest with schema strataloop.prospective-policy.v1, study_key, horizon,
ordered input_sha256 list, study_ns, candidate_rule and incumbent_rule.
The producer supplies the prospective-review.v1 terminal ledger.

The checker binds these fields, verifies unique ordered input digests,
checks coverage/early termination, recomputes integer nanosecond balances,
and rejects unsupported authority claims. The unit tests contain synthetic
positive and negative controls. These are not measured economic gains.

Important: this checks reported arithmetic only. The consumer must obtain
the study cost and manifest independently; the existing runtime does not yet
produce a consumer-owned preregistration. No certificate replay, timestamp
authentication, signature, semantic CNF identity or evaluator provenance.
Never treat review_eligible as approval to deploy.

Reuse in-toto Statement and Simple Verification Result when integrating
authenticated artifacts (https://github.com/in-toto/attestation/blob/main/spec/predicates/svr.md).
OpenTelemetry GenAI evaluation events already carry evaluator scores
(https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-events.md).
This module neither replaces them nor claims conformance. Next gate:
consumer-owned preregistration, actual raw inputs and paired certificates,
then an independent external reproduction. US-04 and US-12E/F remain open.

## SAT certificate replay extension

`python -m strataloop.prospective_sat_review --policy policy.json --review review.json --certificates certificates.json --inputs cnf-directory`

Each consumer-pinned input is named by its SHA-256 plus .cnf. Certificate
document schema strataloop.prospective-sat-certificates.v1 contains study_key
and ordered pairs (input_sha256, baseline_witness, candidate_witness).
Each witness is a complete 0/1 assignment or null for no certificate.
The existing DIMACS verifier checks both arms; a producer's completion flag
must match certificate coverage. Exact clause-multiset duplicates are rejected.
Timing, stability, actual policy execution and training-set disjointness
remain unauthenticated. No UNSAT proof support or general equivalence claim.
Runtime certificate export and independently frozen consumer policy remain open.
Synthetic controls are not evidence of net benefit.

Prior art: https://satcompetition.github.io/2026/rules.html and
https://satcompetition.github.io/2026/output.html. Reuse existing proof
checkers for future UNSAT support, not a new proof calculus.

## Runtime export boundary

A fresh pending study can bind consumer-supplied policy bytes using
`PerceptionRuntime.bind_consumer_policy(policy_raw)`. It validates the
study, rules, costs, horizon and ordered input list before the first step.
Binding is optional for compatibility with historical experiments; an
unbound study is not a consumer-preregistered experiment. This API does
not establish who authored the policy or when it was independently
committed. At terminal completion `prospective_step` returns both
`review` and `certificates`, retaining independent copies in memory.
The certificates are actual runtime witnesses, not generated from the
completion flag. The consumer rechecks raw input and both witnesses.
The end-to-end unit test injects a pending study and deliberately charges
a large synthetic study cost to exercise a negative result; it does not
demonstrate discovery, screening eligibility, positive economics or RSI.
Persistent storage, external policy provenance and actual eligible
research-to-deployment experiments remain open.
