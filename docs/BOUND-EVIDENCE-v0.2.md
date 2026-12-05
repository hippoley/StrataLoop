# Baseline-bound evidence v0.2

US-04: close baseline substitution in the portable v0.1 comparator.
Previously both baseline and candidate were producer-reported, so a
producer could inflate baseline cost while preserving cohort and evaluator.
The v0.2 consumer supplies three separate documents: trusted policy,
baseline bytes and candidate bytes. The policy pins SHA-256 of exact
baseline bytes; compare only after matching that digest. Candidate cannot
replace policy or baseline identity. Documents are bounded to 1 MB.
No canonical JSON requirement: exact bytes are the identity.

Run: python -m strataloop.bound_evidence --policy POLICY --baseline BASELINE --candidate CANDIDATE

The baseline snapshot and policy must originate from a trusted channel.
Candidate metrics, cohort identity and evaluator execution are still
reported claims. This is not signed provenance, authorization, independent
replay, or statistical validation. v0.1 remains for compatibility and
must not be used where baseline substitution matters.

Prior art / integration boundaries:
- in-toto Statement and validation: https://github.com/in-toto/attestation/blob/main/docs/validation.md
  (digest binding; future signed attestation integration, not implemented).
- IPASIR2 https://github.com/ipasir2/ipasir2 (solver interface, not replace).
- ASlib https://www.coseal.net/aslib/ (algorithm selection evaluation,
  use existing benchmarks rather than invent competing format).
No assertion of standards conformance or novelty.

Next: independent replay of a frozen cohort and per-instance evidence,
then cross-repository consumer. Private repository; no external adoption.
