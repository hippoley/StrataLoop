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
