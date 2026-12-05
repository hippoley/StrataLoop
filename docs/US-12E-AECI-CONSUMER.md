# US-12E: same-owner cross-repository consumer

StrataLoop CI #107 passed seven jobs and its new archive audit reported
18,432 certificates from a newly generated report. Separately, the exact
historical CI #104 ZIP was rehashed and replayed locally. AECI now has a
separate Node implementation and consumer-owned digest policy in draft
[PR #54](https://github.com/hippoley/Agent-Execution-Conformance-Infrastructure/pull/54).
Local Node v22.16.0 replay verified 18,432 historical certificates, with
execution_authorized=false. Four negative/positive test cases passed;
local git object hashes of code, policy, tests matched remote blobs.

Evidence: [cross-repository receipt](../evidence/aeci-consumption-ci104.json).
The AECI test-only workflow is isolated from production execution and its
latest status must be checked. No Python import, no solver invocation,
no production dispatch. This is actual offline data consumption by a
separate repository, not a deployed package dependency or independent
organization adoption. AECI remains private; AMC is public and its existing
durable evidence registry is for recovery facts, not research attestations.
Do not publish private evidence or repurpose recovery claims.

Prior-art criteria: ACM artifact evaluation separates functional/reusable
artifacts from independent reproduction
(https://www.sigsac.org/ccs/CCS2026/call-for/call-for-artifacts.html).
in-toto SVR documents verifier identity and policy references
(https://github.com/in-toto/attestation/blob/main/spec/predicates/svr.md).
No badge, signature, standards conformance, or originality claim.

Next: preserve the historical input beyond Actions retention; add a
consumer-owned execution environment and external benchmark, then invite
a non-author consumer only after release scope is approved.
