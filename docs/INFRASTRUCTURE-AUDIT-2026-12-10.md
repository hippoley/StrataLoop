# Infrastructure position and user-story audit — 2026-12-10

Scope: development PR #1 at 2dd1b5b22f7dd7def200e5e707b76a6af09478f7,
CI 48466813462 passed. Private, same-owner research; not a release.
This audit supersedes the prioritization (not the historical evidence) in
ROADMAP.md and the 2026-12-03 research ledger.

## Position hypothesis

An independent consumer should be able to decide whether an improvement
claim is comparable, correct within its stated scope, and economically
worth further review, without trusting the producer's summary or adopting
its optimizer. Reuse existing optimizer, evaluator and provenance systems.
Do not claim a new standard, signed provenance, novel SAT theory or RSI.

Prior art to integrate rather than duplicate:
- GEPA: https://gepa.dev/blog/archive/2026/
- A-Evolve: https://github.com/A-EVO-Lab/a-evolve
- in-toto: https://github.com/in-toto/attestation
- evaluation claim preservation draft (not a standard):
  https://datatracker.ietf.org/doc/draft-abak-ai-evaluation-claim-preservation/
- preservation/cost research: https://arxiv.org/abs/2611.07624

## User stories and exit gates

| Story | Evidence / state | Remaining exit gate |
|---|---|---|
| US-01 fault attribution | RealityRouter, public-dev probe | field failure with evaluator/runtime attribution |
| US-02 placement | synthetic tournament | same real cohort, real alternative mechanisms |
| US-03 resources | budget checks, reported timing | measured device RAM, energy, latency; trusted measurement |
| US-04 comparison | bound_evidence pins baseline bytes | independent evaluator replay and candidate provenance |
| US-05 optimizer | GEPA interface tests | provider-backed optimization and receipt |
| US-06 trajectory | NLUSLOT public-dev | observed production trace, consent and unchanged evaluator |
| US-07 edge | local SAT timings not edge metrics | real hardware resource measurement |
| US-08 habit | confidence decay prototype | longitudinal reversible field probe |
| US-09 slow learning | negative findings retained | real skill-vs-weights matched-budget evidence |
| US-10 NP | external pinned SAT and verified witness experiments | broader hard families, UNSAT proof where needed |
| US-11 RSI | bounded hypothesis/refutation and policy experiments | independently audited positive multi-generation economics |
| US-12A-D | local conformance and SQLite atomicity | deployment boundary, revocation and interoperability |
| US-12E | same-owner AECI certificate consumer | real external consumer without producer runtime |
| US-12F | no non-author reproduction established | independent reproduction and recorded discrepancies |
| US-12G | scoped witness transfer | hard misses and independent scope/lineage verification |

## Current engineering gaps

The perception runtime can observe conflicts and search a finite grammar.
Its learned action only skips a constant-witness probe. It does not invent
new SAT algorithms. Previous experiments reported negative meta-learning
and lifetime economics. Prospective comparison is paired counterfactual
timing, not realized production savings. It needs real unseen streams,
a frozen budget, independent review artifact, persistence and consumer
replay. Timing and cohort independence are not authenticated by hashes.

This round retains the completed prospective review in memory and returns
it to the caller, including rule, study key, per-task costs and scope flags.
It freezes the prospective invocation budget. No automatic deployment.
Next: consumer-owned frozen manifest, raw-input/certificate verification,
strict portable wire vectors (reuse bound_evidence rather than replacing
it), and one external optimizer adapter. Require a positive and a negative
control. Do not present a synthetic positive as real net benefit.

## Decision gates

1. Freeze further SAT scheduler tuning unless a predeclared external
   workload reveals a failure in the evidence boundary.
2. Preserve negative findings and separate observed, reproduced and
   authenticated claims. CI success is not non-author reproduction.
3. Package a small consumer example, not the entire experimental runtime.
   Public release requires owner approval and a separate secrets/license
   review; no publication is implied by this document.
4. Seek one independent maintainer's reproduction or concrete integration
   objection. No unsolicited claim of adoption or standards alignment.
5. Reassess after two integration attempts or 30 days: if consumers prefer
   existing formats, contribute the missing cost/retention test upstream
   instead of building a competing protocol. This is a decision rule,
   not a scheduled task.

## Success evidence

6–12 months: versioned executable vectors, immutable source revision,
independent reproduction/discrepancy and a real consumer integration.
5–10 years: durable maintenance of a useful verification interface and
repeat consumer use, not a promise of reputation. LLM-generated producer
code is replaceable; independent evidence semantics may remain valuable,
but this hypothesis must survive actual adoption.
